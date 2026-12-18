import serial
import time
from datetime import datetime
import os
import re

class Higrometro310:
    """
    Versão FINAL - Higrômetro 310 COMLINK
    Funcionando perfeitamente!
    """
    
    def __init__(self, porta='COM7'):
        self.porta = porta
        self.baudrate = 9600
        self.conexao = None
        self.debug = False  # Mude para True se quiser ver mensagens de debug
        
    def conectar(self):
        """Abre conexão com a porta"""
        try:
            print(f"Conectando à {self.porta}...", end=' ', flush=True)
            self.conexao = serial.Serial(
                port=self.porta,
                baudrate=self.baudrate,
                bytesize=serial.EIGHTBITS,
                parity=serial.PARITY_NONE,
                stopbits=serial.STOPBITS_ONE,
                timeout=2
            )
            self.conexao.setRTS(True)
            self.conexao.setDTR(True)
            time.sleep(0.5)
            self.conexao.reset_input_buffer()
            self.conexao.reset_output_buffer()
            print("✓ OK")
            return True
        except Exception as e:
            print(f"\n✗ Erro: {e}")
            return False
    
    def desconectar(self):
        """Fecha conexão"""
        if self.conexao and self.conexao.is_open:
            self.conexao.close()
    
    def handshake(self):
        """Tenta handshake com o sensor (Cx -> Ok)"""
        try:
            self.conexao.reset_input_buffer()
            self.conexao.write(b'Cx')
            self.conexao.flush()
            time.sleep(0.2)
            
            if self.conexao.in_waiting >= 2:
                resposta = self.conexao.read(2)
                return resposta == b'Ok'
            return False
        except:
            return False
    
    def ler_temperatura(self):
        """
        Lê temperatura do sensor
        Retorna: float ou None
        """
        try:
            # Tenta handshake (mas não é obrigatório)
            if self.handshake():
                if self.debug:
                    print("  ✓ Handshake OK")
            else:
                if self.debug:
                    print("  ⚠ Handshake falhou, continuando...")
            
            # Pequena pausa
            time.sleep(0.1)
            
            # Limpa buffer e envia comando de leitura
            self.conexao.reset_input_buffer()
            self.conexao.write(b'Sy')
            self.conexao.flush()
            
            # Aguarda resposta
            time.sleep(0.3)
            
            # Lê dados
            if self.conexao.in_waiting > 0:
                dados = self.conexao.read(self.conexao.in_waiting)
                texto = dados.decode('ascii', errors='ignore')
                
                if self.debug:
                    print(f"  Dados: '{texto}'")
                
                # Extrai número usando regex
                match = re.search(r'[+-]?\d+\.?\d*', texto)
                if match:
                    return float(match.group())
            
            return None
            
        except Exception as e:
            if self.debug:
                print(f"  Erro: {e}")
            return None
    
    def ler_com_retry(self, tentativas=3):
        """
        Tenta ler múltiplas vezes em caso de falha
        """
        for tentativa in range(tentativas):
            temp = self.ler_temperatura()
            if temp is not None:
                return temp
            time.sleep(0.2)
        return None
    
    def monitorar(self, intervalo_minutos=15):
        """
        Monitora temperatura em intervalo definido
        """
        print("\n" + "=" * 60)
        print(f"MONITORAMENTO HIGRÔMETRO 310")
        print(f"Intervalo: {intervalo_minutos} minuto(s)")
        print("=" * 60)
        
        if not self.conectar():
            return
        
        # Cria arquivos se não existirem
        if not os.path.exists('temperatura.txt'):
            with open('temperatura.txt', 'w') as f:
                f.write("")
        
        if not os.path.exists('historico_temperatura.txt'):
            with open('historico_temperatura.txt', 'w') as f:
                f.write("Data_Hora,Temperatura_C\n")
        
        print("\nPressione Ctrl+C para parar")
        print("-" * 60)
        
        leituras_sucesso = 0
        leituras_falha = 0
        
        try:
            while True:
                # Tenta leitura
                temperatura = self.ler_com_retry(2)
                
                if temperatura is not None:
                    leituras_sucesso += 1
                    
                    # Salva apenas o valor (formato simples)
                    with open('temperatura.txt', 'w') as f:
                        f.write(f"{temperatura:.1f}")
                    
                    # Salva no histórico (com data)
                    with open('historico_temperatura.txt', 'a') as f:
                        f.write(f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')},{temperatura:.1f}\n")
                    
                    print(f"[{datetime.now().strftime('%H:%M:%S')}] {temperatura:.1f}°C")
                else:
                    leituras_falha += 1
                    print(f"[{datetime.now().strftime('%H:%M:%S')}] Falha na leitura")
                
                # Estatísticas a cada 10 leituras
                if (leituras_sucesso + leituras_falha) % 10 == 0:
                    taxa = (leituras_sucesso / (leituras_sucesso + leituras_falha)) * 100
                    print(f"  📊 Taxa de sucesso: {taxa:.1f}%")
                
                # Aguarda intervalo
                print(f"Aguardando {intervalo_minutos} minuto(s)...")
                time.sleep(intervalo_minutos * 60)
                
        except KeyboardInterrupt:
            print("\n\n" + "=" * 60)
            print("MONITORAMENTO ENCERRADO")
            print(f"Leituras com sucesso: {leituras_sucesso}")
            print(f"Leituras com falha: {leituras_falha}")
            if leituras_sucesso + leituras_falha > 0:
                taxa = (leituras_sucesso / (leituras_sucesso + leituras_falha)) * 100
                print(f"Taxa de sucesso: {taxa:.1f}%")
            print("=" * 60)
        finally:
            self.desconectar()
    
    def teste_rapido(self, num_leituras=5):
        """
        Faz N leituras rápidas para teste
        """
        print("\n" + "=" * 60)
        print(f"TESTE RÁPIDO - {num_leituras} LEITURAS")
        print("=" * 60)
        
        if not self.conectar():
            return
        
        sucessos = 0
        
        for i in range(num_leituras):
            temp = self.ler_com_retry(2)
            
            if temp is not None:
                sucessos += 1
                print(f"{i+1}. {temp:.1f}°C ✓")
            else:
                print(f"{i+1}. Falha ✗")
            
            time.sleep(0.5)
        
        print("-" * 40)
        print(f"Sucesso: {sucessos}/{num_leituras} ({sucessos/num_leituras*100:.1f}%)")
        
        self.desconectar()

def menu():
    sensor = Higrometro310('COM7')
    
    while True:
        print("\n" + "=" * 60)
        print("HIGRÔMETRO 310 - COMLINK")
        print("=" * 60)
        print("1. Teste rápido (5 leituras)")
        print("2. Monitorar a cada 1 minuto")
        print("3. Monitorar a cada 15 minutos")
        print("4. Sair")
        print("=" * 60)
        
        opcao = input("Escolha: ")
        
        if opcao == '1':
            sensor.teste_rapido(5)
        elif opcao == '2':
            sensor.monitorar(1)
        elif opcao == '3':
            sensor.monitorar(15)
        elif opcao == '4':
            print("Encerrando...")
            break

if __name__ == "__main__":
    menu()