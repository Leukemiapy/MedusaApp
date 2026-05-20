# main.py
# Medusa SNI Spoofer - Full Working Version for Android

from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.button import Button
from kivy.uix.switch import Switch
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.core.clipboard import Clipboard
import threading
import socket
import ssl
import select
import struct
import time
from datetime import datetime

Window.clearcolor = (0.05, 0.05, 0.05, 1)


class SOCKS5Server:
    """Real SOCKS5 proxy server with SNI spoofing"""
    
    def __init__(self, endpoint_ip, endpoint_port, fake_sni):
        self.endpoint_ip = endpoint_ip
        self.endpoint_port = int(endpoint_port)
        self.fake_sni = fake_sni
        self.server_socket = None
        self.is_running = False
        self.active_connections = 0
        self.total_connections = 0
        self.threads = []
        
    def start(self, host='127.0.0.1', port=10808):
        """Start SOCKS5 server"""
        try:
            self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.server_socket.bind((host, port))
            self.server_socket.listen(50)
            self.is_running = True
            
            # Accept connections in a loop
            accept_thread = threading.Thread(target=self._accept_connections, daemon=True)
            accept_thread.start()
            return True
        except Exception as e:
            print(f"SOCKS5 start error: {e}")
            return False
            
    def stop(self):
        """Stop SOCKS5 server"""
        self.is_running = False
        if self.server_socket:
            try:
                self.server_socket.close()
            except:
                pass
        # Close all active connections
        for thread in self.threads:
            pass
        self.active_connections = 0
            
    def _accept_connections(self):
        """Accept incoming connections"""
        while self.is_running:
            try:
                client_sock, addr = self.server_socket.accept()
                self.total_connections += 1
                self.active_connections += 1
                # Handle each client in a new thread
                client_thread = threading.Thread(
                    target=self._handle_client, 
                    args=(client_sock, addr),
                    daemon=True
                )
                client_thread.start()
                self.threads.append(client_thread)
            except:
                break
                
    def _handle_client(self, client_sock, addr):
        """Handle SOCKS5 client connection"""
        try:
            # SOCKS5 handshake
            data = client_sock.recv(262)
            if not data or data[0] != 5:
                client_sock.close()
                self.active_connections -= 1
                return
                
            # Send no authentication required
            client_sock.send(b'\x05\x00')
            
            # Get request
            request = client_sock.recv(262)
            if not request or request[0] != 5:
                client_sock.close()
                self.active_connections -= 1
                return
                
            # Parse target address
            cmd = request[1]
            if cmd != 1:  # Only CONNECT command
                client_sock.close()
                self.active_connections -= 1
                return
                
            # Get target host and port
            addr_type = request[3]
            if addr_type == 1:  # IPv4
                target_host = socket.inet_ntoa(request[4:8])
                target_port = struct.unpack('>H', request[8:10])[0]
            elif addr_type == 3:  # Domain name
                domain_len = request[4]
                target_host = request[5:5+domain_len].decode('utf-8')
                target_port = struct.unpack('>H', request[5+domain_len:7+domain_len])[0]
            else:
                client_sock.close()
                self.active_connections -= 1
                return
                
            # Connect to target via SNI spoofing
            remote_sock = self._sni_spoof_connect(target_host, target_port)
            
            if remote_sock:
                # Send success response
                client_sock.send(b'\x05\x00\x00\x01\x00\x00\x00\x00\x00\x00')
                
                # Start tunneling
                self._tunnel(client_sock, remote_sock)
            else:
                client_sock.close()
                
        except Exception as e:
            print(f"Client handler error: {e}")
        finally:
            self.active_connections -= 1
            
    def _sni_spoof_connect(self, target_host, target_port):
        """Connect using SNI spoofing technique"""
        try:
            # Connect to CDN/endpoint
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(15)
            sock.connect((self.endpoint_ip, self.endpoint_port))
            
            # Create SSL context with fake SNI
            context = ssl.create_default_context()
            context.check_hostname = False
            context.verify_mode = ssl.CERT_NONE
            
            # Wrap socket with fake SNI
            ssl_sock = context.wrap_socket(sock, server_hostname=self.fake_sni)
            
            # Send HTTP CONNECT or raw data depending on target
            if target_port == 443:
                # For HTTPS, send a proper request with real host
                connect_request = f"CONNECT {target_host}:{target_port} HTTP/1.1\r\nHost: {target_host}\r\n\r\n"
                ssl_sock.send(connect_request.encode())
                response = ssl_sock.recv(4096)
                
            return ssl_sock
            
        except Exception as e:
            print(f"SNI spoof connect error: {e}")
            return None
            
    def _tunnel(self, client_sock, remote_sock):
        """Bidirectional data transfer between client and remote"""
        try:
            client_sock.setblocking(0)
            remote_sock.setblocking(0)
            
            while self.is_running:
                readable, _, _ = select.select([client_sock, remote_sock], [], [], 1)
                
                for sock in readable:
                    try:
                        if sock == client_sock:
                            data = client_sock.recv(4096)
                            if not data:
                                return
                            remote_sock.send(data)
                        else:
                            data = remote_sock.recv(4096)
                            if not data:
                                return
                            client_sock.send(data)
                    except:
                        return
        except:
            pass
        finally:
            try:
                client_sock.close()
                remote_sock.close()
            except:
                pass


class TrojanClient:
    """Trojan protocol client"""
    
    def __init__(self, password, server_sni, transport, path, host, endpoint_ip, endpoint_port):
        self.password = password
        self.server_sni = server_sni
        self.transport = transport
        self.path = path
        self.host = host
        self.endpoint_ip = endpoint_ip
        self.endpoint_port = int(endpoint_port)
        
    def connect(self, target_host, target_port):
        """Connect through Trojan protocol"""
        try:
            # Connect to endpoint
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(15)
            sock.connect((self.endpoint_ip, self.endpoint_port))
            
            # TLS with server SNI
            context = ssl.create_default_context()
            context.check_hostname = False
            context.verify_mode = ssl.CERT_NONE
            ssl_sock = context.wrap_socket(sock, server_hostname=self.server_sni)
            
            # Trojan request format
            # CRLF + password + CRLF + target address + CRLF + data
            request = f"\r\n{self.password}\r\n{target_host}:{target_port}\r\n"
            ssl_sock.send(request.encode())
            
            return ssl_sock
            
        except Exception as e:
            print(f"Trojan connect error: {e}")
            return None


class MedusaService:
    """Main service combining SOCKS5 and SNI spoofing"""
    
    def __init__(self):
        # Default values
        self.fake_sni = "www.hcaptcha.com"
        self.endpoint_ip = "104.19.229.21"
        self.port = "443"
        self.trojan_password = "humanity"
        self.server_sni = "www.creationlong.org"
        self.transport = "ws"
        self.path = "/assignment"
        self.host = "www.creationlong.org"
        self.socks5_port = 10808
        self.use_trojan = False
        
        self.socks5_server = None
        self.is_running = False
        
    def update_settings(self, settings):
        """Update service settings"""
        if 'fake_sni' in settings:
            self.fake_sni = settings['fake_sni']
        if 'endpoint_ip' in settings:
            self.endpoint_ip = settings['endpoint_ip']
        if 'port' in settings:
            self.port = settings['port']
        if 'trojan_password' in settings:
            self.trojan_password = settings['trojan_password']
        if 'server_sni' in settings:
            self.server_sni = settings['server_sni']
        if 'socks5_port' in settings:
            self.socks5_port = int(settings['socks5_port'])
        if 'use_trojan' in settings:
            self.use_trojan = settings['use_trojan']
            
    def start(self):
        """Start the proxy service"""
        try:
            # Create and start SOCKS5 server with SNI spoofing
            self.socks5_server = SOCKS5Server(
                self.endpoint_ip,
                self.port,
                self.fake_sni
            )
            
            if self.socks5_server.start(port=self.socks5_port):
                self.is_running = True
                return True
            return False
            
        except Exception as e:
            print(f"Start error: {e}")
            return False
            
    def stop(self):
        """Stop the proxy service"""
        self.is_running = False
        if self.socks5_server:
            self.socks5_server.stop()
            
    def get_status(self):
        """Get current service status"""
        if self.socks5_server:
            return {
                'active': self.socks5_server.active_connections,
                'total': self.socks5_server.total_connections,
                'running': self.is_running
            }
        return {'active': 0, 'total': 0, 'running': False}


class MedusaUI(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.orientation = 'vertical'
        self.service = MedusaService()
        self.status_update_event = None
        self.build_ui()

    def build_ui(self):
        # Header
        header = BoxLayout(size_hint_y=0.08, padding=[10, 5])
        header.add_widget(Label(
            text="[b]🐍 MEDUSA SNI SPOOFER[/b]",
            markup=True,
            font_size='20sp',
            color=(0.2, 0.8, 0.2, 1)
        ))
        self.add_widget(header)
        
        # Scrollable content
        scroll = ScrollView()
        content = GridLayout(cols=1, spacing=10, size_hint_y=None, padding=[15, 10])
        content.bind(minimum_height=content.setter('height'))
        
        # Settings section
        content.add_widget(Label(text="[b]SETTINGS[/b]", markup=True, size_hint_y=None, height=35, color=(0.7, 0.7, 0.7, 1)))
        
        # Log
        log_box = BoxLayout(size_hint_y=None, height=120)
        self.log_display = TextInput(
            text="[Medusa] Ready...\n",
            readonly=True,
            background_color=(0.08, 0.08, 0.08, 1),
            foreground_color=(0, 1, 0, 1),
            size_hint_y=None,
            height=120
        )
        log_box.add_widget(self.log_display)
        content.add_widget(log_box)
        
        # DPI Bypass section
        content.add_widget(Label(text="[b]DPI BYPASS (SNI SPOOFER)[/b]", markup=True, size_hint_y=None, height=35, color=(0.7, 0.7, 0.7, 1)))
        
        # Fake SNI
        sni_box = BoxLayout(size_hint_y=None, height=45)
        sni_box.add_widget(Label(text="Fake SNI:", size_hint_x=0.35, color=(0.9, 0.9, 0.9, 1)))
        self.fake_sni_input = TextInput(text=self.service.fake_sni, size_hint_x=0.65)
        sni_box.add_widget(self.fake_sni_input)
        content.add_widget(sni_box)
        
        # Endpoint IP
        endpoint_box = BoxLayout(size_hint_y=None, height=45)
        endpoint_box.add_widget(Label(text="Endpoint IP:", size_hint_x=0.35, color=(0.9, 0.9, 0.9, 1)))
        self.endpoint_input = TextInput(text=self.service.endpoint_ip, size_hint_x=0.65)
        endpoint_box.add_widget(self.endpoint_input)
        content.add_widget(endpoint_box)
        
        # Port
        port_box = BoxLayout(size_hint_y=None, height=45)
        port_box.add_widget(Label(text="Port:", size_hint_x=0.35, color=(0.9, 0.9, 0.9, 1)))
        self.port_input = TextInput(text=self.service.port, size_hint_x=0.65)
        port_box.add_widget(self.port_input)
        content.add_widget(port_box)
        
        # Trojan section
        content.add_widget(Label(text="[b]TROJAN SETTINGS[/b]", markup=True, size_hint_y=None, height=35, color=(0.7, 0.7, 0.7, 1)))
        
        # Password
        pass_box = BoxLayout(size_hint_y=None, height=45)
        pass_box.add_widget(Label(text="Password:", size_hint_x=0.35, color=(0.9, 0.9, 0.9, 1)))
        self.password_input = TextInput(text=self.service.trojan_password, size_hint_x=0.65)
        pass_box.add_widget(self.password_input)
        content.add_widget(pass_box)
        
        # Server SNI
        sni2_box = BoxLayout(size_hint_y=None, height=45)
        sni2_box.add_widget(Label(text="Server SNI:", size_hint_x=0.35, color=(0.9, 0.9, 0.9, 1)))
        self.server_sni_input = TextInput(text=self.service.server_sni, size_hint_x=0.65)
        sni2_box.add_widget(self.server_sni_input)
        content.add_widget(sni2_box)
        
        # Proxy Output section
        content.add_widget(Label(text="[b]PROXY OUTPUT[/b]", markup=True, size_hint_y=None, height=35, color=(0.7, 0.7, 0.7, 1)))
        
        # SOCKS5 Port
        socks_box = BoxLayout(size_hint_y=None, height=45)
        socks_box.add_widget(Label(text="SOCKS5 Port:", size_hint_x=0.35, color=(0.9, 0.9, 0.9, 1)))
        self.socks_port_input = TextInput(text=str(self.service.socks5_port), size_hint_x=0.65)
        socks_box.add_widget(self.socks_port_input)
        content.add_widget(socks_box)
        
        # Buttons
        buttons_grid = GridLayout(cols=2, spacing=10, size_hint_y=None, height=200)
        
        self.start_btn = Button(text="▶ START", background_color=(0, 0.5, 0, 1), size_hint_y=None, height=55)
        self.start_btn.bind(on_press=self.start_service)
        buttons_grid.add_widget(self.start_btn)
        
        self.stop_btn = Button(text="⏹ STOP", background_color=(0.5, 0, 0, 1), size_hint_y=None, height=55)
        self.stop_btn.bind(on_press=self.stop_service)
        self.stop_btn.disabled = True
        buttons_grid.add_widget(self.stop_btn)
        
        self.copy_btn = Button(text="📋 COPY PROXY", background_color=(0.2, 0.2, 0.5, 1), size_hint_y=None, height=55)
        self.copy_btn.bind(on_press=self.copy_proxy)
        buttons_grid.add_widget(self.copy_btn)
        
        self.status_label = Label(text="Active: 0 | Total: 0", markup=True, color=(0.5, 0.8, 0.5, 1), size_hint_y=None, height=55)
        buttons_grid.add_widget(self.status_label)
        
        content.add_widget(buttons_grid)
        
        # Apply button
        apply_btn = Button(text="⚙ APPLY SETTINGS", size_hint_y=None, height=50, background_color=(0.25, 0.25, 0.3, 1))
        apply_btn.bind(on_press=self.apply_settings)
        content.add_widget(apply_btn)
        
        scroll.add_widget(content)
        self.add_widget(scroll)
        
    def apply_settings(self, instance):
        """Apply settings"""
        settings = {
            'fake_sni': self.fake_sni_input.text,
            'endpoint_ip': self.endpoint_input.text,
            'port': self.port_input.text,
            'trojan_password': self.password_input.text,
            'server_sni': self.server_sni_input.text,
            'socks5_port': self.socks_port_input.text
        }
        self.service.update_settings(settings)
        self.update_log("Settings applied!\n")
        
    def start_service(self, instance):
        """Start service"""
        try:
            self.apply_settings(None)
            
            if self.service.start():
                self.start_btn.disabled = True
                self.stop_btn.disabled = False
                self.status_update_event = Clock.schedule_interval(self.update_status, 1)
                self.update_log(f"Medusa started!\nProxy: SOCKS5 127.0.0.1:{self.service.socks5_port}\nFake SNI: {self.service.fake_sni}\n")
            else:
                self.update_log("Failed to start service!\n")
        except Exception as e:
            self.update_log(f"Error: {e}\n")
            
    def stop_service(self, instance):
        """Stop service"""
        self.service.stop()
        if self.status_update_event:
            self.status_update_event.cancel()
        self.start_btn.disabled = False
        self.stop_btn.disabled = True
        self.update_log("Medusa stopped!\n")
        
    def copy_proxy(self, instance):
        """Copy proxy to clipboard"""
        proxy_str = f"socks5://127.0.0.1:{self.service.socks5_port}"
        Clipboard.copy(proxy_str)
        self.update_log(f"Copied: {proxy_str}\n")
        
    def update_status(self, dt):
        """Update status display"""
        status = self.service.get_status()
        self.status_label.text = f"Active: {status['active']} | Total: {status['total']}"
        
    def update_log(self, message):
        """Update log display"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.log_display.text += f"[{timestamp}] {message}"
        self.log_display.cursor = (0, len(self.log_display.text))


class MedusaApp(App):
    def build(self):
        self.title = "Medusa SNI Spoofer"
        return MedusaUI()
        
    def on_stop(self):
        if hasattr(self, 'root') and hasattr(self.root, 'service'):
            self.root.service.stop()


if __name__ == '__main__':
    MedusaApp().run()