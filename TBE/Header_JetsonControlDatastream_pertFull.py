#June 9 2025 Viconside
import socket
import threading
import time  
class StreamJetson:

    def __init__(self, server_ip, port_number):
        self.server_ip = server_ip
        self.port_number = port_number
        self.connection = False
        self.client_socket = None
        self.client_address = None
        self._send_lock = threading.Lock()

    def send_data(self, data):
        """Send one newline-terminated packet to the Jetson right away.

        This used to only store the packet for a polling thread that slept
        time.sleep(0.001) between checks. On Windows with Python < 3.11 that
        sleep lasts ~15.6 ms, and any packet written meanwhile was overwritten,
        so frames were dropped. Raises on a socket error, as before the caller
        treats any exception as a failed send.
        """
        if self.client_socket is None:
            raise ConnectionError("No Jetson connected")
        with self._send_lock:
            self.client_socket.sendall((data + '\n').encode('utf-8'))

    def handle_client(self, client_socket, client_address):
        print(f"[NEW CONNECTION] Jetson connected from {client_address}.")
        client_socket.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)  # Disable Nagle's algorithm for low latency
        self.connection = True
        try:
            # Sending now happens directly in send_data; this thread only keeps
            # the connection open until the main script closes it.
            while self.connection:
                time.sleep(0.1)
        except ConnectionResetError:
            print(f"[ERROR] Connection with {client_address} lost.")
            self.connection = False
        finally:
            client_socket.close()
            print(f"[DISCONNECTED] Jetson disconnected.")

    def start_server(self):
        server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        
        try:
            # Try binding to the specified IP and port
            server.bind((self.server_ip, self.port_number))
            print(f"[LISTENING] Server is listening on {self.server_ip}:{self.port_number}")
        except PermissionError:
            print(f"[ERROR] Permission denied for {self.server_ip}:{self.port_number}")
            # Try binding to localhost instead
            try:
                server.bind(('localhost', self.port_number))
                self.server_ip = 'localhost'
                print(f"[LISTENING] Server is listening on localhost:{self.port_number}")
            except:
                # If that fails, let the system assign a port
                server.bind(('localhost', 0))
                self.server_ip, self.port_number = server.getsockname()
                print(f"[LISTENING] Server is listening on {self.server_ip}:{self.port_number}")
        except OSError as e:
            print(f"[ERROR] Socket error: {e}")
            # Try with system-assigned port
            try:
                server.bind(('localhost', 0))
                self.server_ip, self.port_number = server.getsockname()
                print(f"[LISTENING] Server is listening on {self.server_ip}:{self.port_number}")
            except Exception as e:
                print(f"[FATAL ERROR] Cannot start server: {e}")
                return
        
        server.listen()

        while True:
            try:
                self.client_socket, self.client_address = server.accept()
                # Handle each client connection in a new thread
                client_thread = threading.Thread(target=self.handle_client, args=(self.client_socket, self.client_address))
                client_thread.start()
                print(f"[ACTIVE CONNECTIONS] {threading.active_count() - 1}")
            except Exception as e:
                print(f"[ERROR] Error accepting connection: {e}")
                break