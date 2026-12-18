import serial
import time

def testar_comunicacao():
    porta = 'COM7'
    baud = 9600
    
    try:
        print(f"Conectando ao Arduino na porta {porta}...")
        arduino = serial.Serial(porta, baud, timeout=2)
        time.sleep(3)  # Aguarda mais tempo para inicialização
        
        print("Lendo dados do Arduino (mostrando TODOS os dados recebidos):")
        print("-" * 50)
        
        # Limpa o buffer
        arduino.reset_input_buffer()
        
        # Tenta ler por 10 segundos
        start_time = time.time()
        while time.time() - start_time < 10:
            if arduino.in_waiting > 0:
                linha = arduino.readline().decode('utf-8', errors='ignore').strip()
                print(f"Recebido: '{linha}' (bytes: {linha.encode('utf-8') if linha else 'vazio'})")
            else:
                print("Aguardando dados...")
            time.sleep(0.5)
            
        arduino.close()
        
    except Exception as e:
        print(f"Erro: {e}")

if __name__ == "__main__":
    testar_comunicacao()