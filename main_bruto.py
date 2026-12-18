import serial
import time
from datetime import datetime
import os
import serial.tools.list_ports
import re

class SensorCOMLINKP1346_RS485:
    def __init__(self, porta='COM7'):
        self.porta = porta
        self.baudrate = 9600  # Nome correto da variável
        self.bytesize = serial.EIGHTBITS
        self.parity = serial.PARITY_NONE
        self.stopbits = serial.STOPBITS_ONE
        self.timeout = 2
        self.conexao = None
        
    def conectar(self):
        """Estabelece conexão com a porta"""
        try:
            self.desconectar()
            
            print(f"Conectando à {self.porta}...", end=" ", flush=True)
            self.conexao = serial.Serial(
                port=self.porta,
                baudrate=self.baudrate,  # CORRIGIDO: era 'baundrate'
                bytesize=self.bytesize,
                parity=self.parity,
                stopbits=self.stopbits,
                timeout=self.timeout
            )
            
            self.conexao.setRTS(True)
            self.conexao.setDTR(True)
            
            time.sleep(0.5)
            self.conexao.reset_input_buffer()
            
            print("✓ OK")
            return True
            
        except serial.SerialException as e:
            print(f"\nErro ao conectar: {e}")
            return False
    
    def desconectar(self):
        """Fecha a conexão de forma segura"""
        if self.conexao and self.conexao.is_open:
            try:
                self.conexao.close()
            except:
                pass
            self.conexao = None
            time.sleep(0.2)
    
    def ler_dados_sem_comando(self, tempo=2):
        """Apenas escuta a porta sem enviar comandos"""
        if not self.conectar():
            return None
        
        dados_coletados = []
        print(f"\nEscutando porta por {tempo} segundos...")
        
        inicio = time.time()
        while time.time() - inicio < tempo:
            if self.conexao.in_waiting > 0:
                dados = self.conexao.read(self.conexao.in_waiting)
                if dados:
                    dados_coletados.append(dados)
                    print(f"\n📥 Dado recebido espontaneamente:")
                    print(f"   HEX: {dados.hex()}")
                    try:
                        texto = dados.decode('ascii', errors='ignore')
                        texto_limpo = ''.join(c for c in texto if c.isprintable() or c in '\r\n')
                        if texto_limpo:
                            print(f"   TXT: {repr(texto_limpo)}")
                    except:
                        pass
            else:
                print(".", end="", flush=True)
                time.sleep(0.1)
        
        print("\nEscuta concluída")
        self.desconectar()
        return dados_coletados
    
    def enviar_comando(self, comando, descricao=""):
        """Envia um comando e retorna a resposta"""
        if not self.conectar():
            return None
        
        try:
            # Limpa buffer antes de enviar
            time.sleep(0.2)
            self.conexao.reset_input_buffer()
            
            print(f"\n📤 Enviando: {descricao or comando}")
            
            if isinstance(comando, str):
                comando_bytes = comando.encode('ascii')
                print(f"   HEX: {comando_bytes.hex()}")
            else:
                comando_bytes = comando
                print(f"   HEX: {comando_bytes.hex()}")
            
            self.conexao.write(comando_bytes)
            self.conexao.flush()
            
            # Aguarda resposta
            time.sleep(0.5)
            
            respostas = []
            if self.conexao.in_waiting > 0:
                dados = self.conexao.read(self.conexao.in_waiting)
                if dados:
                    respostas.append(dados)
                    print(f"📥 Resposta ({len(dados)} bytes):")
                    print(f"   HEX: {dados.hex()}")
                    
                    # Tenta interpretar
                    try:
                        texto = dados.decode('ascii', errors='ignore')
                        texto_limpo = ''.join(c for c in texto if c.isprintable() or c in '\r\n')
                        if texto_limpo:
                            print(f"   TXT: {repr(texto_limpo)}")
                    except:
                        pass
                    
                    # Tenta extrair temperatura
                    temp = self._extrair_temperatura(dados)
                    if temp:
                        print(f"   🌡️ TEMPERATURA: {temp:.1f}°C")
            else:
                print("   Sem resposta")
            
            return respostas
            
        except Exception as e:
            print(f"   Erro: {e}")
            return None
        finally:
            self.desconectar()
    
    def _extrair_temperatura(self, dados):
        """Extrai temperatura dos dados"""
        if not dados:
            return None
        
        # Tenta como texto
        try:
            texto = dados.decode('ascii', errors='ignore')
            # Procura padrões de temperatura
            padroes = [
                r'T\s*=\s*([-+]?\d+\.?\d*)',
                r'TEMP\s*[:=]\s*([-+]?\d+\.?\d*)',
                r'([-+]?\d+\.?\d*)\s*[°C]',
                r'([-+]?\d+\.?\d*)'
            ]
            
            for padrao in padroes:
                match = re.search(padrao, texto, re.IGNORECASE)
                if match:
                    temp = float(match.group(1))
                    if -40 <= temp <= 125:
                        return temp
        except:
            pass
        
        # Tenta como dados binários (2 bytes)
        if len(dados) >= 2:
            # Tenta big endian
            valor = int.from_bytes(dados[:2], 'big')
            if 0 <= valor <= 1000:
                temp = valor / 10.0
                if -40 <= temp <= 125:
                    return temp
            
            # Tenta little endian
            valor = int.from_bytes(dados[:2], 'little')
            if 0 <= valor <= 1000:
                temp = valor / 10.0
                if -40 <= temp <= 125:
                    return temp
        
        return None
    
    def testar_todos_comandos(self):
        """Testa uma bateria de comandos possíveis"""
        print("\n" + "=" * 60)
        print("TESTANDO COMANDOS")
        print("=" * 60)
        
        # Primeiro escuta sem enviar nada
        self.ler_dados_sem_comando(3)
        
        # Comandos em ASCII
        print("\n" + "-" * 40)
        print("COMANDOS ASCII")
        print("-" * 40)
        
        comandos_ascii = [
            ('T', 'Comando T simples'),
            ('T\r', 'T com CR'),
            ('T\n', 'T com LF'),
            ('T\r\n', 'T com CRLF'),
            ('temp', 'temp'),
            ('TEMP', 'TEMP'),
            ('TEMP\r\n', 'TEMP com CRLF'),
            ('read', 'read'),
            ('READ', 'READ'),
            ('?', 'Interrogação'),
            ('?\r\n', '? com CRLF'),
            ('V', 'Versão'),
            ('STATUS', 'Status'),
            ('DATA', 'Data'),
            ('GET', 'GET'),
            ('S', 'S'),
        ]
        
        for cmd, desc in comandos_ascii:
            self.enviar_comando(cmd, desc)
            time.sleep(0.5)
        
        # Comandos em HEX
        print("\n" + "-" * 40)
        print("COMANDOS HEX")
        print("-" * 40)
        
        comandos_hex = [
            (bytes([0x02, 0x54, 0x03]), 'STX T ETX'),
            (bytes([0x02, 0x54, 0x45, 0x4D, 0x50, 0x03]), 'STX TEMP ETX'),
            (bytes([0x01, 0x03, 0x00, 0x00, 0x00, 0x01]), 'Modbus 01'),
            (bytes([0x01, 0x04, 0x00, 0x00, 0x00, 0x01]), 'Modbus 02'),
            (bytes([0xF7, 0x03, 0x00, 0x00, 0x00, 0x01]), 'Modbus broadcast'),
            (bytes([0x00, 0x00, 0x00, 0x00]), '4 zeros'),
            (bytes([0xFF, 0xFF, 0xFF, 0xFF]), '4 FF'),
        ]
        
        for cmd, desc in comandos_hex:
            self.enviar_comando(cmd, desc)
            time.sleep(0.5)
    
    def monitorar(self, intervalo_minutos=1):
        """Monitora a temperatura em intervalo definido"""
        print("\n" + "=" * 60)
        print("INICIANDO MONITORAMENTO")
        print(f"Porta: {self.porta}")
        print(f"Intervalo: {intervalo_minutos} minuto(s)")
        print("Ctrl+C para parar")
        print("=" * 60)
        
        # Cria arquivo de histórico
        if not os.path.exists('historico_temperatura.txt'):
            with open('historico_temperatura.txt', 'w') as f:
                f.write("Data_Hora,Temperatura_C\n")
        
        contador = 0
        
        try:
            while True:
                contador += 1
                hora_atual = datetime.now().strftime('%H:%M:%S')
                print(f"\n[{hora_atual}] Leitura #{contador}")
                
                # Tenta diferentes métodos de leitura
                temperatura = None
                
                # Método 1: Escuta sem comando
                dados = self.ler_dados_sem_comando(2)
                if dados:
                    for dado in dados:
                        temp = self._extrair_temperatura(dado)
                        if temp:
                            temperatura = temp
                            break
                
                # Método 2: Se não achou, tenta comandos
                if not temperatura:
                    comandos_teste = ['T\r\n', 'TEMP\r\n', '?\r\n']
                    for cmd in comandos_teste:
                        print(f"  Tentando comando: {cmd.strip()}")
                        respostas = self.enviar_comando(cmd)
                        if respostas:
                            for resp in respostas:
                                temp = self._extrair_temperatura(resp)
                                if temp:
                                    temperatura = temp
                                    break
                        if temperatura:
                            break
                        time.sleep(0.5)
                
                # Salva resultado
                if temperatura is not None:
                    # Salva apenas a temperatura
                    with open('temperatura.txt', 'w') as f:
                        f.write(f"{temperatura:.1f}")
                    
                    # Salva no histórico
                    with open('historico_temperatura.txt', 'a') as f:
                        f.write(f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')},{temperatura:.1f}\n")
                    
                    print(f"\n✅ Temperatura: {temperatura:.1f}°C")
                else:
                    print(f"\n❌ Nenhuma temperatura detectada")
                
                # Aguarda o intervalo
                print(f"\nAguardando {intervalo_minutos} minuto(s)...")
                for i in range(intervalo_minutos * 60, 0, -1):
                    if i % 10 == 0:
                        print(f"  Próxima leitura em {i:2d}s...", end='\r')
                    time.sleep(1)
                print(" " * 40, end='\r')
                
        except KeyboardInterrupt:
            print("\n\n✓ Monitoramento encerrado")
        finally:
            self.desconectar()

def main():
    print("=" * 60)
    print("   SENSOR COMLINK P1346 via RS485")
    print("   Configuração: 9600 8N1")
    print("=" * 60)
    
    sensor = SensorCOMLINKP1346_RS485('COM7')
    
    while True:
        print("\n" + "=" * 60)
        print("MENU PRINCIPAL:")
        print("1. Apenas escutar (sem enviar comandos)")
        print("2. Testar bateria de comandos")
        print("3. Enviar comando personalizado")
        print("4. Monitorar a cada 1 minuto (teste)")
        print("5. Monitorar a cada 15 minutos (final)")
        print("6. Sair")
        print("=" * 60)
        
        opcao = input("Escolha: ")
        
        if opcao == '1':
            sensor.ler_dados_sem_comando(10)
            
        elif opcao == '2':
            sensor.testar_todos_comandos()
            
        elif opcao == '3':
            cmd = input("Digite o comando (texto ou hex ex: 54 0D 0A): ")
            try:
                # Tenta interpretar como hex
                if ' ' in cmd:
                    bytes_cmd = bytes([int(x, 16) for x in cmd.split()])
                else:
                    bytes_cmd = cmd.encode('ascii')
                sensor.enviar_comando(bytes_cmd, "Personalizado")
            except:
                print("Comando inválido")
                
        elif opcao == '4':
            sensor.monitorar(intervalo_minutos=1)
            
        elif opcao == '5':
            sensor.monitorar(intervalo_minutos=15)
            
        elif opcao == '6':
            print("Encerrando...")
            break

if __name__ == "__main__":
    main()