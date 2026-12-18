import serial
import time
from datetime import datetime
import os

# Configuração da porta serial
PORTA_ARDUINO = 'COM3'  # Valor padrão, será atualizado se necessário
BAUD_RATE = 9600

def encontrar_porta_arduino():
    """Tenta encontrar automaticamente a porta do Arduino"""
    import serial.tools.list_ports
    
    ports = serial.tools.list_ports.comports()
    for port in ports:
        if 'Arduino' in port.description or 'USB Serial' in port.description:
            return port.device
    return None

def ler_temperatura_arduino(porta):
    """Lê a temperatura enviada pelo Arduino"""
    try:
        # Conecta ao Arduino
        with serial.Serial(porta, BAUD_RATE, timeout=2) as arduino:
            # Limpa o buffer
            time.sleep(2)
            arduino.reset_input_buffer()
            
            # Lê uma linha da serial
            linha = arduino.readline().decode('utf-8').strip()
            
            if linha and linha != "ERRO":
                try:
                    temperatura = float(linha)
                    return temperatura
                except ValueError:
                    print(f"Valor inválido recebido: {linha}")
                    return None
            else:
                print("Erro na leitura do sensor")
                return None
                
    except serial.SerialException as e:
        print(f"Erro ao conectar com Arduino: {e}")
        print(f"Verifique se a porta {porta} está correta")
        return None

def salvar_temperatura(porta):
    """Função principal para ler e salvar temperatura"""
    temperatura = ler_temperatura_arduino(porta)
    
    if temperatura is not None:
        # Salva apenas o valor da temperatura
        with open('temperatura.txt', 'w') as arquivo:
            arquivo.write(str(round(temperatura, 1)))
        
        # Opcional: Salva histórico com data/hora
        with open('historico_temperatura.txt', 'a') as historico:
            historico.write(f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')},{round(temperatura,1)}\n")
        
        hora = datetime.now().strftime("%H:%M:%S")
        print(f"[{hora}] Temperatura: {temperatura:.1f}°C")
        return True
    else:
        print("Falha na leitura da temperatura")
        return False

def main():
    """Loop principal com intervalo de 15 minutos"""
    global PORTA_ARDUINO  # Agora declarado no início da função
    
    print("=== Monitor de Temperatura Arduino ===")
    print("Pressione Ctrl+C para parar\n")
    
    # Tenta encontrar porta automaticamente
    porta_auto = encontrar_porta_arduino()
    if porta_auto:
        print(f"Porta encontrada automaticamente: {porta_auto}")
        PORTA_ARDUINO = porta_auto
    else:
        print(f"Usando porta configurada: {PORTA_ARDUINO}")
        print("Se não funcionar, verifique a porta no Device Manager")
    
    # Cria cabeçalho do histórico se não existir
    if not os.path.exists('historico_temperatura.txt'):
        with open('historico_temperatura.txt', 'w') as f:
            f.write("Data_Hora,Temperatura_C\n")
    
    try:
        while True:
            salvar_temperatura(PORTA_ARDUINO)
            
            # Aguarda 15 minutos (900 segundos)
            print(f"Aguardando 15 minutos até próxima leitura...\n")
            time.sleep(900)
            
    except KeyboardInterrupt:
        print("\nPrograma encerrado pelo usuário")
    except Exception as e:
        print(f"Erro: {e}")

if __name__ == "__main__":
    main()