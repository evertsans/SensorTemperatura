import serial
import time
import re

def teste_direto():
    """Teste direto da comunicação com o sensor"""
    
    porta = 'COM7'
    
    try:
        print("=" * 50)
        print("TESTE DIRETO DO SENSOR")
        print("=" * 50)
        
        # Conecta
        ser = serial.Serial(porta, 9600, timeout=2)
        ser.setRTS(True)
        ser.setDTR(True)
        print(f"✓ Conectado à {porta}")
        
        # Handshake
        print("\n1. Testando handshake (Cx):")
        ser.reset_input_buffer()
        ser.write(b'Cx')
        ser.flush()
        time.sleep(0.3)
        
        if ser.in_waiting > 0:
            resp = ser.read(ser.in_waiting)
            print(f"   Resposta: {resp} - HEX: {resp.hex()}")
        else:
            print("   Sem resposta")
        
        # Leitura
        print("\n2. Testando leitura (Sy):")
        ser.reset_input_buffer()
        ser.write(b'Sy')
        ser.flush()
        time.sleep(0.5)
        
        if ser.in_waiting > 0:
            dados = ser.read(ser.in_waiting)
            print(f"   Dados brutos: {dados}")
            print(f"   HEX: {dados.hex()}")
            
            # Tenta decodificar
            try:
                texto = dados.decode('ascii', errors='ignore')
                print(f"   Texto: '{texto}'")
                
                # Extrai números
                numeros = re.findall(r'[+-]?\d+\.?\d*', texto)
                print(f"   Números encontrados: {numeros}")
                
                if len(numeros) >= 2:
                    print(f"   ✓ Temperatura: {numeros[0]}°C")
                    print(f"   ✓ Umidade: {numeros[1]}%")
                elif len(numeros) == 1:
                    print(f"   ✓ Temperatura: {numeros[0]}°C")
                    print(f"   ✗ Umidade não encontrada")
                else:
                    print("   ✗ Nenhum número encontrado")
            except:
                print("   Erro ao decodificar")
        else:
            print("   Sem resposta")
        
        # Múltiplas leituras
        print("\n3. Fazendo 5 leituras consecutivas:")
        for i in range(5):
            ser.reset_input_buffer()
            ser.write(b'Sy')
            ser.flush()
            time.sleep(0.3)
            
            if ser.in_waiting > 0:
                dados = ser.read(ser.in_waiting)
                texto = dados.decode('ascii', errors='ignore')
                numeros = re.findall(r'[+-]?\d+\.?\d*', texto)
                
                if len(numeros) >= 2:
                    print(f"   {i+1}: Temp={numeros[0]}°C, Umid={numeros[1]}%")
                elif len(numeros) == 1:
                    print(f"   {i+1}: Temp={numeros[0]}°C, Umid=N/A")
                else:
                    print(f"   {i+1}: Falha")
            else:
                print(f"   {i+1}: Sem resposta")
            
            time.sleep(0.5)
        
        ser.close()
        print("\n" + "=" * 50)
        
    except Exception as e:
        print(f"Erro: {e}")

if __name__ == "__main__":
    teste_direto()