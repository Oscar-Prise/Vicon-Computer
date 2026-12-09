# Live view of the treadmill COP in Teleplot: no treadmill control, no Jetson, no Nexus.
# Reads the COP from the Vicon DataStream, runs the same gait segmentation as main_TBE,
# and sends both to Teleplot so you can step on the plates and watch the signals.
#
# Teleplot (Live dashboard) shows two charts:
#   cop  : cop_R, cop_L (raw COP Cy, 0 when the foot is off the plate)
#   gait : gait_pct_R, gait_pct_L (0-100, what main_TBE sends the Jetson x 100)
#
# Usage (from the TBE folder, with Vicon running and Teleplot open in VS Code):
#   python live_cop_teleplot.py                 # runs until Ctrl+C
#   python live_cop_teleplot.py --duration 60   # stops after 60 s

from vicon_dssdk import ViconDataStream
from utils_gait_seg import GaitSegmenter
from utils_rdVicon import connect_vicon, read_frame_signals
import argparse
import socket
import time

TELEPLOT_ADDR = ("127.0.0.1", 47269)  # Teleplot's default UDP port


def main():
    parser = argparse.ArgumentParser(description="Stream treadmill COP and gait % to Teleplot.")
    parser.add_argument("--duration", type=float, default=0, help="Seconds to run (0: until Ctrl+C)")
    parser.add_argument("--host", default="localhost:801", help="Vicon host, server:port")
    parser.add_argument("--window", type=int, default=5, help="Gait cycles averaged for gait %%")
    args = parser.parse_args()

    try:
        client = connect_vicon(args.host)
    except ViconDataStream.DataStreamException as e:
        print("Handled data stream error", e)
        return

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    segmenter = GaitSegmenter(avg_window_cycles=args.window)
    segmenter.reset()

    print("Streaming COP to Teleplot. Press Ctrl+C to stop.", flush=True)
    start = last_print = time.time()
    try:
        while not args.duration or time.time() - start < args.duration:
            signals = read_frame_signals(client)
            now = time.time()
            segmenter.update_side(segmenter.right, signals.cop_r, now)
            segmenter.update_side(segmenter.left, signals.cop_l, now)

            try:
                # UDP lines are "name,label:value" with no leading ">"
                # (over UDP, Teleplot 2 reads a ">" line as a text log)
                sock.sendto((f"cop_R,cop:{signals.cop_r:.4f}\n"
                             f"cop_L,cop:{signals.cop_l:.4f}\n"
                             f"gait_pct_R,gait:{100 * segmenter.right.percent_gc:.1f}\n"
                             f"gait_pct_L,gait:{100 * segmenter.left.percent_gc:.1f}\n").encode(),
                            TELEPLOT_ADDR)
            except OSError:
                pass

            for side, name in ((segmenter.right, "RIGHT"), (segmenter.left, "LEFT")):
                if side.heel_strike:
                    print(f"{name} heel strike", flush=True)

            # A heartbeat in the terminal, so you can see it is alive without Teleplot
            if now - last_print >= 2.0:
                print(f"  cop_R {signals.cop_r:8.4f} | cop_L {signals.cop_l:8.4f} | "
                      f"gait R {100 * segmenter.right.percent_gc:5.1f}% L {100 * segmenter.left.percent_gc:5.1f}%",
                      flush=True)
                last_print = now
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        sock.close()


if __name__ == "__main__":
    main()
