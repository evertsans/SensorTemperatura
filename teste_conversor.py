def checklist_hardware():
    """Checklist para verificar o hardware"""
    
    print("=" * 60)
    print("CHECKLIST DE HARDWARE")
    print("=" * 60)
    
    questoes = [
        "O LED do conversor USB-RS485 acende?",
        "O sensor COMLINK tem algum LED indicador?",
        "O sensor está recebendo alimentação externa?",
        "Os fios estão conectados corretamente? (A, B, GND)",
        "Já tentou inverter os fios A e B?",
        "A distância entre o sensor e o conversor é grande? (>10m)",
        "Tem resistor de terminação (120Ω) instalado?"
    ]
    
    for i, questao in enumerate(questoes, 1):
        print(f"\n{i}. {questao}")
        resp = input("   Resposta (s/n/?): ")
        
        if resp == '?':
            if i == 3:
                print("   → Sensores RS485 geralmente precisam de alimentação externa")
                print("     O conversor USB normalmente NÃO fornece energia")
            elif i == 5:
                print("   → Tente trocar os fios A e B de lugar")
            elif i == 7:
                print("   → Em redes longas, pode ser necessário resistor de 120Ω")
    
    print("\n" + "=" * 60)
    print("PRÓXIMOS PASSOS:")
    print("1. Garanta que o sensor está alimentado")
    print("2. Verifique todas as conexões")
    print("3. Teste o conversor com loopback")
    print("4. Se possível, teste com outro software (ex: Modbus Scanner)")
    print("=" * 60)

if __name__ == "__main__":
    checklist_hardware()