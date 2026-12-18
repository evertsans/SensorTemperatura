# teste_lm35.py
import serial
import time

def teste_rapido():
    porta = input("Porta COM (ex: COM7): ")
    
    try:
        arduino = serial.Serial(porta, 9600, timeout=2)
        time.sleep(2)
        
        print("Lendo temperatura do LM35 (Ctrl+C para parar):")
        print("-" * 40)
        
        while True:
            if arduino.in_waiting > 0:
                linha = arduino.readline().decode('utf-8').strip()
                try:
                    temp = float(linha)
                    print(f"Temperatura: {temp:.1f}°C")
                except:
                    print(f"Dado bruto: {linha}")
            
    except KeyboardInterrupt:
        print("\nTeste encerrado")
        arduino.close()
    except Exception as e:
        print(f"Erro: {e}")

if __name__ == "__main__":
    teste_rapido()