import serial
import time

def testar_modbus_completo():
    """
    Testa todas as combinações possíveis de Modbus
    """
    
    porta = 'COM7'
    
    # Endereços comuns
    enderecos = [1, 2, 3, 4, 5, 10, 20, 50, 100, 247, 255]
    
    # Funções Modbus comuns
    funcoes = [0x03, 0x04]  # Read Holding Registers, Read Input Registers
    
    # Registros iniciais para testar
    registros = [0x0000, 0x0001, 0x0002, 0x0003, 0x0100, 0x0200]
    
    print("Testando Modbus com todas combinações...")
    
    def calcular_crc(dados):
        crc = 0xFFFF
        for byte in dados:
            crc ^= byte
            for _ in range(8):
                if crc & 0x0001:
                    crc = (crc >> 1) ^ 0xA001
                else:
                    crc >>= 1
        return crc
    
    try:
        ser = serial.Serial(porta, 9600, timeout=1)
        ser.setRTS(True)
        ser.setDTR(True)
        
        total_testes = len(enderecos) * len(funcoes) * len(registros)
        testados = 0
        
        for endereco in enderecos:
            for funcao in funcoes:
                for registro in registros:
                    testados += 1
                    print(f"\rTestando {testados}/{total_testes}...", end="", flush=True)
                    
                    # Monta quadro Modbus
                    quadro = bytearray()
                    quadro.append(endereco)
                    quadro.append(funcao)
                    quadro.append((registro >> 8) & 0xFF)
                    quadro.append(registro & 0xFF)
                    quadro.append(0x00)  # Quantidade high
                    quadro.append(0x01)  # Quantidade low (1 registro)
                    
                    crc = calcular_crc(quadro)
                    quadro.append(crc & 0xFF)
                    quadro.append((crc >> 8) & 0xFF)
                    
                    # Envia
                    ser.reset_input_buffer()
                    ser.write(quadro)
                    ser.flush()
                    time.sleep(0.3)
                    
                    # Lê resposta
                    if ser.in_waiting > 0:
                        resp = ser.read(ser.in_waiting)
                        if len(resp) >= 5:  # Tamanho mínimo de resposta Modbus
                            print(f"\n\n✓ RESPOSTA ENCONTRADA!")
                            print(f"  Endereço: {endereco}")
                            print(f"  Função: {hex(funcao)}")
                            print(f"  Registro: {hex(registro)}")
                            print(f"  Resposta: {resp.hex()}")
                            
                            # Tenta extrair valor
                            if len(resp) >= 7:
                                valor = (resp[3] << 8) | resp[4]
                                print(f"  Valor bruto: {valor}")
                                print(f"  Possível temperatura: {valor/10:.1f}°C")
                            
                            input("\nPressione Enter para continuar...")
        
        print("\nTeste concluído")
        ser.close()
        
    except Exception as e:
        print(f"\nErro: {e}")

if __name__ == "__main__":
    testar_modbus_completo()