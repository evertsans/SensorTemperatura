import serial
import time
from datetime import datetime
import threading

class SensorKeepAlive:
    """
    Mantém o sensor ligado enviando comandos periódicos
    e tenta capturar respostas
    """
    
    def __init__(self, porta='COM7'):
        self.porta = porta
        self.baudrate = 9600
        self.conexao = None
        self.keep_alive = False
        self.ultima_resposta = None
        
    def conectar(self):
        """Abre conexão com a porta"""
        try:
            self.conexao = serial.Serial(
                port=self.porta,
                baudrate=self.baudrate,
                timeout=1
            )
            self.conexao.setRTS(True)
            self.conexao.setDTR(True)
            time.sleep(0.5)
            self.conexao.reset_input_buffer()
            return True
        except Exception as e:
            print(f"Erro ao conectar: {e}")
            return False
    
    def desconectar(self):
        """Fecha conexão"""
        if self.conexao and self.conexao.is_open:
            self.conexao.close()
    
    def enviar_comando(self, cmd_bytes, desc="Comando"):
        """Envia comando e retorna resposta"""
        if not self.conexao or not self.conexao.is_open:
            return None
        
        try:
            # Limpa buffer antes
            time.sleep(0.1)
            self.conexao.reset_input_buffer()
            
            # Envia
            self.conexao.write(cmd_bytes)
            self.conexao.flush()
            
            # Aguarda resposta
            time.sleep(0.3)
            
            if self.conexao.in_waiting > 0:
                resposta = self.conexao.read(self.conexao.in_waiting)
                self.ultima_resposta = resposta
                return resposta
            
            return None
            
        except Exception as e:
            print(f"Erro no comando: {e}")
            return None
    
    def keep_alive_loop(self, intervalo=2):
        """
        Loop que mantém o sensor ligado enviando comandos periódicos
        """
        comandos_keep = [
            b'T\r\n',
            b'?',
            b'\x01\x03\x00\x00\x00\x01',
        ]
        
        cmd_index = 0
        while self.keep_alive:
            try:
                # Envia comando para manter vivo
                cmd = comandos_keep[cmd_index % len(comandos_keep)]
                print(f"\r[Keep-alive] Enviando: {cmd.hex()[:10]}...", end="", flush=True)
                
                resp = self.enviar_comando(cmd)
                
                if resp:
                    print(f"\n✅ RESPOSTA! {resp.hex()}")
                
                cmd_index += 1
                time.sleep(intervalo)
                
            except Exception as e:
                print(f"\nErro no keep-alive: {e}")
                time.sleep(1)
    
    def monitorar_com_keep_alive(self):
        """
        Monitora temperatura mantendo sensor ligado
        """
        
        print("=" * 60)
        print("MONITORAMENTO COM KEEP-ALIVE")
        print("=" * 60)
        
        if not self.conectar():
            print("Falha na conexão")
            return
        
        # Inicia thread de keep-alive
        self.keep_alive = True
        keep_thread = threading.Thread(target=self.keep_alive_loop, args=(2,))
        keep_thread.daemon = True
        keep_thread.start()
        
        print("\n✅ Keep-alive ativo (comandos a cada 2 segundos)")
        print("Pressione Ctrl+C para parar")
        print("-" * 60)
        
        try:
            while True:
                # A cada 15 minutos, tenta ler temperatura especificamente
                print(f"\n[{datetime.now().strftime('%H:%M:%S')}] Tentando leitura de temperatura...")
                
                # Tenta diferentes comandos de temperatura
                comandos_temp = [
                    (b'T\r\n', "T"),
                    (b'TEMP\r\n', "TEMP"),
                    (b'?', "?"),
                ]
                
                temperatura = None
                
                for cmd, desc in comandos_temp:
                    print(f"  Testando {desc}...")
                    resp = self.enviar_comando(cmd)
                    
                    if resp:
                        print(f"  ✅ Resposta: {resp.hex()}")
                        
                        # Tenta extrair temperatura
                        try:
                            # Tenta como texto
                            texto = resp.decode('ascii', errors='ignore')
                            import re
                            nums = re.findall(r'[-+]?\d*\.?\d+', texto)
                            if nums:
                                temp = float(nums[0])
                                if -40 <= temp <= 125:
                                    temperatura = temp
                                    print(f"  🌡️ Temperatura: {temp}°C")
                                    break
                        except:
                            pass
                        
                        # Tenta como binário
                        if len(resp) >= 2:
                            valor = int.from_bytes(resp[:2], 'big')
                            if 0 <= valor <= 1000:
                                temp = valor / 10.0
                                if -40 <= temp <= 125:
                                    temperatura = temp
                                    print(f"  🌡️ Temperatura (bin): {temp}°C")
                                    break
                    
                    time.sleep(0.5)
                
                # Salva resultado
                if temperatura:
                    with open('temperatura.txt', 'w') as f:
                        f.write(f"{temperatura:.1f}")
                    
                    with open('historico_temperatura.txt', 'a') as f:
                        f.write(f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')},{temperatura:.1f}\n")
                    
                    print(f"\n✅ Temperatura salva: {temperatura:.1f}°C")
                else:
                    print(f"\n❌ Não foi possível ler temperatura")
                
                # Aguarda 15 minutos (mas mantém keep-alive)
                print("\nAguardando 15 minutos... (keep-alive continua)")
                for i in range(15 * 60):
                    if i % 60 == 0:
                        print(f"\r  {i//60} min...", end="", flush=True)
                    time.sleep(1)
                print()
                
        except KeyboardInterrupt:
            print("\n\nParando...")
        finally:
            self.keep_alive = False
            time.sleep(1)
            self.desconectar()
            print("Conexão encerrada")

def teste_keep_alive_simples():
    """
    Teste simples para verificar comportamento
    """
    
    porta = 'COM7'
    
    print("=" * 60)
    print("TESTE DE COMPORTAMENTO")
    print("=" * 60)
    
    try:
        ser = serial.Serial(porta, 9600, timeout=1)
        ser.setRTS(True)
        ser.setDTR(True)
        
        print("\n✅ Sensor LIGADO")
        
        # Envia alguns comandos
        for i in range(5):
            print(f"\nComando {i+1}: enviando T...")
            ser.write(b'T\r\n')
            ser.flush()
            time.sleep(0.5)
            
            if ser.in_waiting > 0:
                resp = ser.read(ser.in_waiting)
                print(f"  Resposta: {resp.hex()}")
            
            time.sleep(2)
        
        print("\n⏸️  Parando de enviar comandos por 10 segundos...")
        print("Observe se o sensor desliga...")
        
        for i in range(10):
            time.sleep(1)
            print(f"  {i+1}s...")
        
        print("\n📤 Enviando comando novamente...")
        ser.write(b'T\r\n')
        ser.flush()
        time.sleep(0.5)
        
        if ser.in_waiting > 0:
            resp = ser.read(ser.in_waiting)
            print(f"Resposta: {resp.hex()}")
            print("\n✅ Sensor respondeu - ele apenas dormiu, não desligou")
        else:
            print("\n❌ Sem resposta - sensor desligou/desconectou")
        
        ser.close()
        
    except Exception as e:
        print(f"Erro: {e}")

def main():
    while True:
        print("\n" + "=" * 60)
        print("COMLINK P1346 - MODO KEEP-ALIVE")
        print("=" * 60)
        print("1. Teste simples de comportamento")
        print("2. Monitorar com keep-alive (15 min)")
        print("3. Sair")
        print("=" * 60)
        
        opcao = input("Escolha: ")
        
        if opcao == '1':
            teste_keep_alive_simples()
        elif opcao == '2':
            sensor = SensorKeepAlive('COM7')
            sensor.monitorar_com_keep_alive()
        elif opcao == '3':
            break

if __name__ == "__main__":
    main()