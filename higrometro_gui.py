import serial
import time
from datetime import datetime
import os
import re
import threading
import tkinter as tk
from tkinter import ttk, messagebox, filedialog, Menu
import queue
import webbrowser
import socket
import json
from pathlib import Path
import shutil

class Higrometro310:
    """Classe do sensor - Versão apenas temperatura"""
    
    def __init__(self, porta='COM7'):
        self.porta = porta
        self.baudrate = 9600
        self.conexao = None
        self.ultima_temperatura = None
        self.ultima_leitura = None
        
    def conectar(self, porta=None):
        """Abre conexão com a porta"""
        if porta:
            self.porta = porta
        
        try:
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
            return True, f"Conectado à {self.porta}"
        except Exception as e:
            return False, f"Erro ao conectar: {e}"
    
    def desconectar(self):
        """Fecha conexão"""
        if self.conexao and self.conexao.is_open:
            self.conexao.close()
            return True, "Desconectado com sucesso"
        return False, "Já estava desconectado"
    
    def ler_temperatura(self):
        """
        Lê temperatura do sensor
        Formato: "Ok+27.2882"
        """
        try:
            # Limpa buffer
            self.conexao.reset_input_buffer()
            
            # Envia comando de leitura
            self.conexao.write(b'Sy')
            self.conexao.flush()
            
            # Aguarda resposta
            time.sleep(0.3)
            
            # Lê dados
            if self.conexao.in_waiting > 0:
                dados = self.conexao.read(self.conexao.in_waiting)
                texto = dados.decode('ascii', errors='ignore').strip()
                
                # Extrai o número (depois do "Ok")
                match = re.search(r'[+-]?\d+\.?\d*', texto)
                
                if match:
                    temperatura = float(match.group())
                    self.ultima_temperatura = temperatura
                    self.ultima_leitura = datetime.now()
                    return temperatura, None
                else:
                    return None, "Temperatura não encontrada"
            
            return None, "Sem resposta do sensor"
            
        except Exception as e:
            return None, str(e)
    
    def ler_com_retry(self, tentativas=3):
        """Tenta ler múltiplas vezes"""
        for tentativa in range(tentativas):
            temp, erro = self.ler_temperatura()
            if temp is not None:
                return temp, None
            time.sleep(0.3)
        return None, "Falha após tentativas"


class GerenciadorRede:
    """Gerencia compartilhamento em rede dos dados"""
    
    def __init__(self, pasta_base=None):
        if pasta_base is None:
            self.pasta_base = Path.home() / "Higrometro310_Rede"
        else:
            self.pasta_base = Path(pasta_base)
        
        self.pasta_base.mkdir(exist_ok=True)
        
        # Arquivos por computador
        self.nome_pc = socket.gethostname()
        self.pasta_pc = self.pasta_base / self.nome_pc
        self.pasta_pc.mkdir(exist_ok=True)
        
        # Arquivo principal (apenas temperatura)
        self.arquivo_temp = self.pasta_pc / "TEMP.txt"
        self.arquivo_completo = self.pasta_pc / "dados_completos.txt"
        self.arquivo_json = self.pasta_pc / "dados.json"
        
        # Lista de computadores na rede para enviar
        self.computadores_rede = []
        self.pastas_compartilhadas = []
        
        # Arquivo de configuração
        self.arquivo_config = self.pasta_base / "config_rede.json"
        
        # Carrega configurações salvas
        self.carregar_configuracoes()
        
        # Arquivo de índice com todos os PCs
        self.arquivo_ips = self.pasta_base / "computadores.txt"
        
        # Registra este computador
        self.registrar_computador()
    
    def registrar_computador(self):
        """Registra este computador na rede"""
        try:
            ip = socket.gethostbyname(socket.gethostname())
            with open(self.arquivo_ips, 'a') as f:
                f.write(f"{self.nome_pc},{ip},{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        except:
            pass
    
    def carregar_configuracoes(self):
        """Carrega lista de destinos do arquivo de configuração"""
        try:
            if self.arquivo_config.exists():
                with open(self.arquivo_config, 'r') as f:
                    config = json.load(f)
                    self.pastas_compartilhadas = config.get('destinos', [])
        except:
            pass
    
    def salvar_configuracoes(self):
        """Salva lista de destinos no arquivo de configuração"""
        try:
            config = {
                'destinos': self.pastas_compartilhadas,
                'ultima_atualizacao': datetime.now().isoformat()
            }
            with open(self.arquivo_config, 'w') as f:
                json.dump(config, f, indent=2)
        except:
            pass
    
    def salvar_dados(self, temperatura):
        """Salva dados em múltiplos formatos"""
        agora = datetime.now()
        
        # 1. Arquivo TEMP.txt (apenas temperatura)
        with open(self.arquivo_temp, 'w') as f:
            f.write(f"{temperatura:.1f}")
        
        # 2. Arquivo completo (formato CSV)
        with open(self.arquivo_completo, 'a') as f:
            f.write(f"{agora.strftime('%Y-%m-%d %H:%M:%S')},{temperatura:.1f}\n")
        
        # 3. Arquivo JSON (para APIs)
        dados = {
            'computador': self.nome_pc,
            'timestamp': agora.isoformat(),
            'temperatura': round(temperatura, 1)
        }
        with open(self.arquivo_json, 'w') as f:
            json.dump(dados, f, indent=2)
        
        return True
    
    def adicionar_computador_rede(self, caminho):
        """Adiciona um computador na lista para envio"""
        if caminho and caminho not in self.pastas_compartilhadas:
            self.pastas_compartilhadas.append(caminho)
            self.salvar_configuracoes()
            return True
        return False
    
    def remover_computador_rede(self, caminho):
        """Remove um computador da lista"""
        if caminho in self.pastas_compartilhadas:
            self.pastas_compartilhadas.remove(caminho)
            self.salvar_configuracoes()
            return True
        return False
    
    def enviar_para_rede(self):
        """Envia o arquivo TEMP.txt para todos os computadores na lista"""
        if not self.arquivo_temp.exists():
            return 0, 0, "Arquivo local não encontrado"
        
        enviados = 0
        falhas = 0
        erros = []
        
        for destino in self.pastas_compartilhadas:
            try:
                # Converte string para Path
                caminho_destino = Path(destino)
                
                # Cria a pasta se não existir
                caminho_destino.mkdir(parents=True, exist_ok=True)
                
                # Define o nome do arquivo de destino
                arquivo_destino = caminho_destino / "TEMP.txt"
                
                # Copia o arquivo
                shutil.copy2(self.arquivo_temp, arquivo_destino)
                
                # Também copia o JSON se quiser
                if self.arquivo_json.exists():
                    json_destino = caminho_destino / "dados.json"
                    shutil.copy2(self.arquivo_json, json_destino)
                
                enviados += 1
                
            except Exception as e:
                falhas += 1
                erros.append(f"{destino}: {str(e)}")
        
        return enviados, falhas, erros
    
    def listar_computadores_rede(self):
        """Lista todos os computadores na rede"""
        computadores = []
        try:
            with open(self.arquivo_ips, 'r') as f:
                for linha in f:
                    partes = linha.strip().split(',')
                    if len(partes) >= 2:
                        computadores.append({
                            'nome': partes[0],
                            'ip': partes[1],
                            'ultimo': partes[2] if len(partes) > 2 else 'N/A'
                        })
        except:
            pass
        return computadores
    
    def ler_dados_pc(self, nome_pc):
        """Lê dados de outro computador na rede"""
        caminho = self.pasta_base / nome_pc / "dados.json"
        if caminho.exists():
            try:
                with open(caminho, 'r') as f:
                    return json.load(f)
            except:
                pass
        return None


class AplicacaoHigrometro:
    """Interface gráfica - Versão apenas temperatura com rede"""
    
    def __init__(self, root):
        self.root = root
        self.root.title("Higrômetro 310 - Temperatura com Rede")
        self.root.geometry("750x700")
        self.root.minsize(700, 650)
        
        # Sensor
        self.sensor = Higrometro310('COM7')
        self.sensor_conectado = False
        
        # Gerenciador de rede
        self.rede = GerenciadorRede()
        
        # Controle de monitoramento
        self.monitorando = False
        self.intervalo_atual = 15  # minutos
        self.thread_monitor = None
        self.fila_mensagens = queue.Queue()
        
        # Cria o menu
        self.criar_menu()
        
        # Configura interface principal
        self.criar_interface()
        
        # Inicia verificação de mensagens
        self.verificar_fila()
        
        # Tenta conectar automaticamente
        self.root.after(1000, self.conectar_auto)
    
    def criar_menu(self):
        """Cria a barra de menu completa"""
        menubar = Menu(self.root)
        self.root.config(menu=menubar)
        
        # Menu Arquivo
        menu_arquivo = Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Arquivo", menu=menu_arquivo)
        menu_arquivo.add_command(label="Conectar", command=self.menu_conectar)
        menu_arquivo.add_command(label="Desconectar", command=self.menu_desconectar)
        menu_arquivo.add_separator()
        menu_arquivo.add_command(label="Exportar Histórico", command=self.exportar_historico)
        menu_arquivo.add_command(label="Limpar Histórico", command=self.limpar_historico)
        menu_arquivo.add_separator()
        menu_arquivo.add_command(label="Sair", command=self.sair)
        
        # Menu Monitoramento
        menu_monitor = Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Monitoramento", menu=menu_monitor)
        menu_monitor.add_command(label="Leitura Manual", command=self.leitura_manual)
        menu_monitor.add_separator()
        
        # Submenu de intervalo
        self.menu_intervalo = Menu(menu_monitor, tearoff=0)
        menu_monitor.add_cascade(label="Intervalo", menu=self.menu_intervalo)
        
        intervalos = [("1 minuto", "1"), ("5 minutos", "5"), 
                     ("15 minutos", "15"), ("30 minutos", "30"), 
                     ("60 minutos", "60")]
        
        self.intervalo_var = tk.StringVar(value="15")
        
        for texto, valor in intervalos:
            self.menu_intervalo.add_radiobutton(
                label=texto, 
                variable=self.intervalo_var, 
                value=valor,
                command=lambda v=valor: self.mudar_intervalo(v)
            )
        
        menu_monitor.add_separator()
        menu_monitor.add_command(label="Iniciar Monitoramento", command=self.iniciar_monitoramento)
        menu_monitor.add_command(label="Parar Monitoramento", command=self.parar_monitoramento)
        
        # Menu Rede
        menu_rede = Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Rede", menu=menu_rede)
        menu_rede.add_command(label="Adicionar Computador na Rede", command=self.adicionar_computador_rede)
        menu_rede.add_command(label="Gerenciar Computadores", command=self.gerenciar_computadores)
        menu_rede.add_separator()
        menu_rede.add_command(label="Ver Computadores na Rede", command=self.ver_computadores)
        menu_rede.add_command(label="Abrir Pasta Local", command=self.abrir_pasta_local)
        menu_rede.add_command(label="Abrir Pasta Compartilhada", command=self.abrir_pasta_rede)
        menu_rede.add_separator()
        menu_rede.add_command(label="Enviar Agora", command=self.enviar_agora)
        menu_rede.add_command(label="Configurar Pasta Rede", command=self.configurar_pasta_rede)
        
        # Menu Ajuda
        menu_ajuda = Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Ajuda", menu=menu_ajuda)
        menu_ajuda.add_command(label="Manual", command=self.abrir_manual)
        menu_ajuda.add_command(label="Sobre", command=self.sobre)
    
    def criar_interface(self):
        """Cria a interface principal"""
        
        # Notebook com abas
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        
        # Aba Principal
        self.aba_principal = ttk.Frame(self.notebook)
        self.notebook.add(self.aba_principal, text="📊 Principal")
        self.criar_aba_principal()
        
        # Aba de Histórico
        self.aba_historico = ttk.Frame(self.notebook)
        self.notebook.add(self.aba_historico, text="📜 Histórico")
        self.criar_aba_historico()
        
        # Aba de Rede
        self.aba_rede = ttk.Frame(self.notebook)
        self.notebook.add(self.aba_rede, text="🌐 Rede")
        self.criar_aba_rede()
        
        # Aba de Configurações
        self.aba_config = ttk.Frame(self.notebook)
        self.notebook.add(self.aba_config, text="⚙ Configurações")
        self.criar_aba_config()
        
        # Barra de status
        self.criar_barra_status()
    
    def criar_aba_principal(self):
        """Cria a aba principal com display de temperatura"""
        frame = ttk.Frame(self.aba_principal, padding="20")
        frame.pack(fill=tk.BOTH, expand=True)
        
        # Título
        titulo = ttk.Label(
            frame, 
            text="HIGRÔMETRO 310",
            font=('Arial', 18, 'bold')
        )
        titulo.pack(pady=(0, 20))
        
        # Display de Temperatura (grande)
        temp_frame = ttk.LabelFrame(frame, text="Temperatura", padding="30")
        temp_frame.pack(fill=tk.BOTH, expand=True, pady=20)
        
        self.label_temp = ttk.Label(
            temp_frame,
            text="--.-",
            font=('Arial', 72, 'bold'),
            foreground='#e74c3c'  # Vermelho
        )
        self.label_temp.pack(expand=True)
        
        ttk.Label(temp_frame, text="°C", font=('Arial', 24)).pack()
        
        # Informações
        info_frame = ttk.Frame(frame)
        info_frame.pack(fill=tk.X, pady=20)
        
        self.label_ultima = ttk.Label(
            info_frame,
            text="Última leitura: ---",
            font=('Arial', 11)
        )
        self.label_ultima.pack(side=tk.LEFT, padx=10)
        
        self.label_proxima = ttk.Label(
            info_frame,
            text="Próxima: ---",
            font=('Arial', 11)
        )
        self.label_proxima.pack(side=tk.RIGHT, padx=10)
        
        # Informações da rede
        rede_info = ttk.LabelFrame(frame, text="Compartilhamento em Rede", padding="10")
        rede_info.pack(fill=tk.X, pady=10)
        
        self.label_rede_info = ttk.Label(
            rede_info,
            text=f"Computador: {self.rede.nome_pc} | Destinos: {len(self.rede.pastas_compartilhadas)}",
            font=('Arial', 10)
        )
        self.label_rede_info.pack(anchor='w')
        
        # Botões
        botoes_frame = ttk.Frame(frame)
        botoes_frame.pack(fill=tk.X, pady=10)
        
        self.btn_manual = ttk.Button(
            botoes_frame,
            text="📊 Leitura Manual",
            command=self.leitura_manual,
            state=tk.DISABLED
        )
        self.btn_manual.pack(side=tk.LEFT, padx=5, expand=True, fill=tk.X)
        
        self.btn_monitor = ttk.Button(
            botoes_frame,
            text="▶ Iniciar Monitoramento",
            command=self.toggle_monitoramento,
            state=tk.DISABLED
        )
        self.btn_monitor.pack(side=tk.LEFT, padx=5, expand=True, fill=tk.X)
        
        self.btn_enviar = ttk.Button(
            botoes_frame,
            text="🌐 Enviar Agora",
            command=self.enviar_agora,
            state=tk.DISABLED
        )
        self.btn_enviar.pack(side=tk.LEFT, padx=5, expand=True, fill=tk.X)
    
    def criar_aba_historico(self):
        """Cria a aba de histórico"""
        frame = ttk.Frame(self.aba_historico, padding="10")
        frame.pack(fill=tk.BOTH, expand=True)
        
        # Treeview para histórico
        colunas = ('id', 'data', 'hora', 'temperatura')
        self.tree = ttk.Treeview(
            frame,
            columns=colunas,
            show='headings',
            height=15
        )
        
        # Configura colunas
        self.tree.heading('id', text='#')
        self.tree.heading('data', text='Data')
        self.tree.heading('hora', text='Hora')
        self.tree.heading('temperatura', text='Temperatura (°C)')
        
        self.tree.column('id', width=40, anchor='center')
        self.tree.column('data', width=90, anchor='center')
        self.tree.column('hora', width=70, anchor='center')
        self.tree.column('temperatura', width=120, anchor='center')
        
        # Scrollbars
        scroll_y = ttk.Scrollbar(frame, orient=tk.VERTICAL, command=self.tree.yview)
        scroll_x = ttk.Scrollbar(frame, orient=tk.HORIZONTAL, command=self.tree.xview)
        self.tree.configure(yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set)
        
        # Grid layout
        self.tree.grid(row=0, column=0, sticky='nsew')
        scroll_y.grid(row=0, column=1, sticky='ns')
        scroll_x.grid(row=1, column=0, sticky='ew')
        
        frame.grid_rowconfigure(0, weight=1)
        frame.grid_columnconfigure(0, weight=1)
        
        # Botões
        botoes_frame = ttk.Frame(frame)
        botoes_frame.grid(row=2, column=0, columnspan=2, pady=10, sticky='ew')
        
        ttk.Button(botoes_frame, text="🔄 Atualizar", command=self.carregar_historico).pack(side=tk.LEFT, padx=5)
        ttk.Button(botoes_frame, text="📤 Exportar CSV", command=self.exportar_historico).pack(side=tk.LEFT, padx=5)
        ttk.Button(botoes_frame, text="🗑 Limpar", command=self.limpar_historico).pack(side=tk.LEFT, padx=5)
        
        # Carrega histórico
        self.carregar_historico()
    
    def criar_aba_rede(self):
        """Cria a aba de rede com lista de destinos"""
        frame = ttk.Frame(self.aba_rede, padding="10")
        frame.pack(fill=tk.BOTH, expand=True)
        
        # Informações locais
        local_frame = ttk.LabelFrame(frame, text="Este Computador", padding="10")
        local_frame.pack(fill=tk.X, pady=5)
        
        ttk.Label(local_frame, text=f"Nome: {self.rede.nome_pc}").pack(anchor='w')
        try:
            ip = socket.gethostbyname(socket.gethostname())
            ttk.Label(local_frame, text=f"IP: {ip}").pack(anchor='w')
        except:
            pass
        ttk.Label(local_frame, text=f"Pasta Local: {self.rede.pasta_pc}").pack(anchor='w')
        
        # Lista de destinos configurados
        destinos_frame = ttk.LabelFrame(frame, text="Computadores na Rede (Destinos)", padding="10")
        destinos_frame.pack(fill=tk.BOTH, expand=True, pady=5)
        
        # Listbox com scrollbar
        listbox_frame = ttk.Frame(destinos_frame)
        listbox_frame.pack(fill=tk.BOTH, expand=True)
        
        scrollbar = ttk.Scrollbar(listbox_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.lista_destinos = tk.Listbox(
            listbox_frame,
            yscrollcommand=scrollbar.set,
            height=6,
            selectmode=tk.SINGLE
        )
        self.lista_destinos.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        scrollbar.config(command=self.lista_destinos.yview)
        
        # Botões para gerenciar destinos
        botoes_destinos = ttk.Frame(destinos_frame)
        botoes_destinos.pack(fill=tk.X, pady=5)
        
        ttk.Button(botoes_destinos, text="➕ Adicionar", 
                  command=self.adicionar_computador_rede).pack(side=tk.LEFT, padx=5)
        ttk.Button(botoes_destinos, text="✖ Remover Selecionado", 
                  command=self.remover_destino).pack(side=tk.LEFT, padx=5)
        ttk.Button(botoes_destinos, text="📁 Abrir Pasta", 
                  command=self.abrir_pasta_destino).pack(side=tk.LEFT, padx=5)
        
        # Computadores na rede (descobertos)
        descobertos_frame = ttk.LabelFrame(frame, text="Computadores Descobertos na Rede", padding="10")
        descobertos_frame.pack(fill=tk.BOTH, expand=True, pady=5)
        
        colunas = ('nome', 'ip', 'ultimo', 'temp')
        self.tree_rede = ttk.Treeview(
            descobertos_frame,
            columns=colunas,
            show='headings',
            height=5
        )
        
        self.tree_rede.heading('nome', text='Computador')
        self.tree_rede.heading('ip', text='IP')
        self.tree_rede.heading('ultimo', text='Última Atividade')
        self.tree_rede.heading('temp', text='Temp (°C)')
        
        self.tree_rede.column('nome', width=120)
        self.tree_rede.column('ip', width=100)
        self.tree_rede.column('ultimo', width=120)
        self.tree_rede.column('temp', width=80, anchor='center')
        
        scroll_descobertos = ttk.Scrollbar(descobertos_frame, orient=tk.VERTICAL, command=self.tree_rede.yview)
        self.tree_rede.configure(yscrollcommand=scroll_descobertos.set)
        
        self.tree_rede.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll_descobertos.pack(side=tk.RIGHT, fill=tk.Y)
        
        ttk.Button(descobertos_frame, text="🔄 Atualizar", 
                  command=self.atualizar_lista_rede).pack(pady=5)
        
        self.atualizar_lista_destinos()
        self.atualizar_lista_rede()
    
    def criar_aba_config(self):
        """Cria a aba de configurações"""
        frame = ttk.Frame(self.aba_config, padding="20")
        frame.pack(fill=tk.BOTH, expand=True)
        
        # Configurações de conexão
        conn_frame = ttk.LabelFrame(frame, text="Conexão Serial", padding="10")
        conn_frame.pack(fill=tk.X, pady=5)
        
        ttk.Label(conn_frame, text="Porta:").grid(row=0, column=0, sticky='w', padx=5)
        self.porta_var = tk.StringVar(value="COM7")
        ttk.Entry(conn_frame, textvariable=self.porta_var, width=10).grid(row=0, column=1, padx=5)
        
        ttk.Label(conn_frame, text="Baud Rate:").grid(row=0, column=2, sticky='w', padx=5)
        ttk.Label(conn_frame, text="9600").grid(row=0, column=3, padx=5)
        
        ttk.Button(conn_frame, text="Testar Conexão", 
                  command=self.testar_conexao).grid(row=1, column=0, columnspan=4, pady=10)
        
        # Configurações de rede
        rede_frame = ttk.LabelFrame(frame, text="Compartilhamento em Rede", padding="10")
        rede_frame.pack(fill=tk.X, pady=5)
        
        ttk.Label(rede_frame, text="Pasta base local:").pack(anchor='w')
        pasta_local_frame = ttk.Frame(rede_frame)
        pasta_local_frame.pack(fill=tk.X, pady=5)
        
        self.pasta_local_var = tk.StringVar(value=str(self.rede.pasta_base))
        ttk.Entry(pasta_local_frame, textvariable=self.pasta_local_var).pack(side=tk.LEFT, fill=tk.X, expand=True)
        ttk.Button(pasta_local_frame, text="📁", command=self.escolher_pasta_local, width=3).pack(side=tk.RIGHT, padx=5)
        
        # Opções de envio
        opcoes_frame = ttk.LabelFrame(frame, text="Opções de Envio", padding="10")
        opcoes_frame.pack(fill=tk.X, pady=5)
        
        self.enviar_auto_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(opcoes_frame, text="Enviar automaticamente após cada leitura",
                       variable=self.enviar_auto_var).pack(anchor='w')
        
        self.manter_historico_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(opcoes_frame, text="Manter histórico completo",
                       variable=self.manter_historico_var).pack(anchor='w')
        
        # Botões
        ttk.Button(frame, text="Salvar Configurações", 
                  command=self.salvar_configuracoes).pack(pady=20)
    
    def criar_barra_status(self):
        """Cria a barra de status"""
        self.status_bar = ttk.Frame(self.root)
        self.status_bar.pack(side=tk.BOTTOM, fill=tk.X)
        
        self.label_conexao = ttk.Label(
            self.status_bar,
            text="🔴 Desconectado",
            relief=tk.SUNKEN,
            padding=(5, 2)
        )
        self.label_conexao.pack(side=tk.LEFT)
        
        self.label_monitor = ttk.Label(
            self.status_bar,
            text="⏹ Monitoramento parado",
            relief=tk.SUNKEN,
            padding=(5, 2)
        )
        self.label_monitor.pack(side=tk.LEFT, padx=5)
        
        self.label_rede_status = ttk.Label(
            self.status_bar,
            text="🌐 Rede: 0 destinos",
            relief=tk.SUNKEN,
            padding=(5, 2)
        )
        self.label_rede_status.pack(side=tk.RIGHT)
    
    # Métodos do menu
    def menu_conectar(self):
        self.conectar_auto()
    
    def menu_desconectar(self):
        if self.sensor_conectado:
            sucesso, msg = self.sensor.desconectar()
            self.sensor_conectado = False
            self.label_conexao.config(text="🔴 Desconectado")
            self.btn_manual.config(state=tk.DISABLED)
            self.btn_monitor.config(state=tk.DISABLED)
            self.btn_enviar.config(state=tk.DISABLED)
            messagebox.showinfo("Desconectado", msg)
    
    def mudar_intervalo(self, valor):
        self.intervalo_atual = int(valor)
        if self.monitorando:
            messagebox.showinfo("Intervalo", f"Intervalo alterado para {self.intervalo_atual} minutos")
    
    def iniciar_monitoramento(self):
        if not self.monitorando:
            self.toggle_monitoramento()
    
    def parar_monitoramento(self):
        if self.monitorando:
            self.toggle_monitoramento()
    
    def gerenciar_computadores(self):
        """Abre janela para gerenciar todos os computadores configurados"""
        dialog = tk.Toplevel(self.root)
        dialog.title("Gerenciar Computadores na Rede")
        dialog.geometry("600x400")
        dialog.transient(self.root)
        dialog.grab_set()
        
        ttk.Label(dialog, text="Computadores Configurados:", 
                 font=('Arial', 12, 'bold')).pack(pady=10)
        
        # Frame com lista e scrollbar
        frame = ttk.Frame(dialog)
        frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        
        scrollbar = ttk.Scrollbar(frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        listbox = tk.Listbox(
            frame,
            yscrollcommand=scrollbar.set,
            height=10
        )
        listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        scrollbar.config(command=listbox.yview)
        
        # Preenche lista
        for destino in self.rede.pastas_compartilhadas:
            listbox.insert(tk.END, destino)
        
        # Botões
        botoes = ttk.Frame(dialog)
        botoes.pack(pady=10)
        
        def adicionar():
            dialog.destroy()
            self.adicionar_computador_rede()
        
        def remover():
            selecao = listbox.curselection()
            if selecao:
                idx = selecao[0]
                caminho = listbox.get(idx)
                if messagebox.askyesno("Confirmar", f"Remover {caminho}?"):
                    self.rede.remover_computador_rede(caminho)
                    self.atualizar_lista_destinos()
                    dialog.destroy()
                    self.gerenciar_computadores()
        
        def testar():
            selecao = listbox.curselection()
            if selecao:
                idx = selecao[0]
                caminho = listbox.get(idx)
                try:
                    if os.path.exists(caminho):
                        messagebox.showinfo("Teste", f"✓ Caminho acessível:\n{caminho}")
                    else:
                        messagebox.showwarning("Teste", f"⚠ Caminho não encontrado:\n{caminho}")
                except:
                    messagebox.showerror("Erro", f"Não foi possível acessar:\n{caminho}")
        
        ttk.Button(botoes, text="➕ Adicionar", command=adicionar).pack(side=tk.LEFT, padx=5)
        ttk.Button(botoes, text="✖ Remover", command=remover).pack(side=tk.LEFT, padx=5)
        ttk.Button(botoes, text="🔍 Testar", command=testar).pack(side=tk.LEFT, padx=5)
        ttk.Button(botoes, text="Fechar", command=dialog.destroy).pack(side=tk.LEFT, padx=5)
    
    def adicionar_computador_rede(self):
        """Abre diálogo para adicionar computador na rede"""
        dialog = tk.Toplevel(self.root)
        dialog.title("Adicionar Computador na Rede")
        dialog.geometry("550x250")
        dialog.transient(self.root)
        dialog.grab_set()
        
        ttk.Label(dialog, text="Caminho da pasta compartilhada:", 
                 font=('Arial', 11)).pack(pady=10)
        
        frame = ttk.Frame(dialog)
        frame.pack(fill=tk.X, padx=20, pady=10)
        
        caminho_var = tk.StringVar()
        entry = ttk.Entry(frame, textvariable=caminho_var, width=50)
        entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        
        ttk.Button(frame, text="📁", 
                  command=lambda: self.escolher_pasta_remota(caminho_var)).pack(side=tk.RIGHT, padx=5)
        
        # Exemplos
        exemplos_frame = ttk.LabelFrame(dialog, text="Exemplos de caminhos", padding="10")
        exemplos_frame.pack(fill=tk.X, padx=20, pady=10)
        
        ttk.Label(exemplos_frame, text="\\\\SERVIDOR\\Compartilhada\\Temperatura", 
                 font=('Arial', 9), foreground='blue').pack(anchor='w')
        ttk.Label(exemplos_frame, text="\\\\192.168.1.100\\dados\\temp", 
                 font=('Arial', 9), foreground='blue').pack(anchor='w')
        ttk.Label(exemplos_frame, text="C:\\Temp\\Rede (pasta local compartilhada)", 
                 font=('Arial', 9), foreground='blue').pack(anchor='w')
        
        botoes = ttk.Frame(dialog)
        botoes.pack(pady=10)
        
        def adicionar():
            caminho = caminho_var.get().strip()
            if caminho:
                if self.rede.adicionar_computador_rede(caminho):
                    self.atualizar_lista_destinos()
                    self.atualizar_status_rede()
                    messagebox.showinfo("Sucesso", f"Destino adicionado:\n{caminho}")
                    dialog.destroy()
                else:
                    messagebox.showwarning("Aviso", "Este destino já está na lista.")
            else:
                messagebox.showwarning("Aviso", "Digite um caminho válido.")
        
        ttk.Button(botoes, text="Adicionar", command=adicionar).pack(side=tk.LEFT, padx=5)
        ttk.Button(botoes, text="Cancelar", command=dialog.destroy).pack(side=tk.LEFT, padx=5)
    
    def escolher_pasta_remota(self, var):
        """Abre diálogo para escolher pasta (tenta mapear rede)"""
        pasta = filedialog.askdirectory(title="Selecione a pasta de destino")
        if pasta:
            var.set(pasta)
    
    def remover_destino(self):
        """Remove o destino selecionado na lista"""
        selecao = self.lista_destinos.curselection()
        if selecao:
            idx = selecao[0]
            caminho = self.lista_destinos.get(idx)
            if messagebox.askyesno("Confirmar", f"Remover destino:\n{caminho}?"):
                self.rede.remover_computador_rede(caminho)
                self.atualizar_lista_destinos()
                self.atualizar_status_rede()
    
    def abrir_pasta_destino(self):
        """Abre a pasta do destino selecionado"""
        selecao = self.lista_destinos.curselection()
        if selecao:
            idx = selecao[0]
            caminho = self.lista_destinos.get(idx)
            try:
                os.startfile(caminho)
            except Exception as e:
                messagebox.showerror("Erro", f"Não foi possível abrir:\n{caminho}\n\n{e}")
    
    def enviar_agora(self):
        """Envia o arquivo para todos os destinos agora"""
        if not self.sensor.ultima_temperatura:
            messagebox.showwarning("Aviso", "Nenhum dado para enviar. Faça uma leitura primeiro.")
            return
        
        if not self.rede.pastas_compartilhadas:
            messagebox.showwarning("Aviso", "Nenhum destino configurado. Adicione computadores na aba Rede.")
            return
        
        enviados, falhas, erros = self.rede.enviar_para_rede()
        
        if falhas == 0:
            messagebox.showinfo("Envio Concluído", 
                f"✅ Arquivo enviado para {enviados} destino(s).")
        else:
            msg = f"📤 Enviados: {enviados}\n❌ Falhas: {falhas}\n\n"
            if erros:
                msg += "Erros:\n" + "\n".join(erros[:3])
            messagebox.showwarning("Envio Parcial", msg)
    
    def ver_computadores(self):
        self.notebook.select(self.aba_rede)
        self.atualizar_lista_rede()
    
    def abrir_pasta_local(self):
        os.startfile(self.rede.pasta_pc)
    
    def abrir_pasta_rede(self):
        os.startfile(self.rede.pasta_base)
    
    def configurar_pasta_rede(self):
        self.notebook.select(self.aba_config)
    
    def testar_conexao(self):
        """Testa a conexão serial"""
        sensor_teste = Higrometro310(self.porta_var.get())
        sucesso, msg = sensor_teste.conectar()
        if sucesso:
            sensor_teste.desconectar()
            messagebox.showinfo("Sucesso", f"Conexão OK: {msg}")
        else:
            messagebox.showerror("Erro", f"Falha na conexão:\n{msg}")
    
    def escolher_pasta_local(self):
        pasta = filedialog.askdirectory(initialdir=self.pasta_local_var.get())
        if pasta:
            self.pasta_local_var.set(pasta)
            # Atualiza pasta base
            self.rede = GerenciadorRede(pasta)
            self.atualizar_lista_destinos()
            self.atualizar_status_rede()
    
    def abrir_manual(self):
        webbrowser.open("https://www.comlink.com.br/manuais")
    
    def sobre(self):
        messagebox.showinfo("Sobre", 
            "Higrômetro 310 - COMLINK\n"
            "Versão 3.0 - com Rede\n\n"
            "Aplicativo para leitura de temperatura\n"
            "via interface serial RS485.\n\n"
            "Funcionalidades de rede:\n"
            "• Envio para múltiplos computadores\n"
            "• Pastas compartilhadas na rede\n"
            "• Histórico local e remoto\n"
            "• Gerenciamento de destinos\n\n"
            "© 2024 - Todos os direitos reservados")
    
    def sair(self):
        self.ao_fechar()
    
    # Métodos principais
    def conectar_auto(self):
        sucesso, mensagem = self.sensor.conectar()
        if sucesso:
            self.sensor_conectado = True
            self.label_conexao.config(text=f"🟢 Conectado - {self.sensor.porta}")
            self.btn_manual.config(state=tk.NORMAL)
            self.btn_monitor.config(state=tk.NORMAL)
            self.btn_enviar.config(state=tk.NORMAL)
            self.leitura_manual()
        else:
            self.label_conexao.config(text="🔴 Desconectado")
    
    def leitura_manual(self):
        if not self.sensor_conectado:
            messagebox.showwarning("Aviso", "Sensor não está conectado!")
            return
        
        self.btn_manual.config(state=tk.DISABLED)
        self.label_temp.config(text="...", foreground='gray')
        
        def ler():
            temp, erro = self.sensor.ler_com_retry(3)
            self.fila_mensagens.put(('leitura', temp, erro))
        
        threading.Thread(target=ler, daemon=True).start()
    
    def toggle_monitoramento(self):
        if not self.sensor_conectado:
            return
        
        if not self.monitorando:
            self.monitorando = True
            self.btn_monitor.config(text="⏹ Parar Monitoramento")
            self.label_monitor.config(text="🟢 Monitorando")
            
            self.thread_monitor = threading.Thread(target=self.monitorar_loop, daemon=True)
            self.thread_monitor.start()
        else:
            self.monitorando = False
            self.btn_monitor.config(text="▶ Iniciar Monitoramento")
            self.label_monitor.config(text="⏹ Monitoramento parado")
    
    def monitorar_loop(self):
        while self.monitorando:
            temp, erro = self.sensor.ler_com_retry(3)
            self.fila_mensagens.put(('monitoramento', temp, erro))
            
            for i in range(self.intervalo_atual * 60):
                if not self.monitorando:
                    break
                if i % 10 == 0:
                    restante = (self.intervalo_atual * 60) - i
                    self.fila_mensagens.put(('contagem', restante))
                time.sleep(1)
    
    def verificar_fila(self):
        try:
            while True:
                tipo, *dados = self.fila_mensagens.get_nowait()
                
                if tipo in ('leitura', 'monitoramento'):
                    temp, erro = dados
                    self.processar_leitura(temp, erro, manual=(tipo == 'leitura'))
                elif tipo == 'contagem':
                    restante = dados[0]
                    minutos = restante // 60
                    segundos = restante % 60
                    self.label_proxima.config(text=f"Próxima: {minutos:02d}:{segundos:02d}")
        except queue.Empty:
            pass
        finally:
            self.root.after(100, self.verificar_fila)
    
    def processar_leitura(self, temp, erro, manual=False):
        if temp is not None:
            self.label_temp.config(text=f"{temp:.1f}", foreground='#e74c3c')
            self.label_ultima.config(text=f"Última leitura: {datetime.now().strftime('%H:%M:%S')}")
            
            # Salva dados localmente
            self.rede.salvar_dados(temp)
            
            # Adiciona ao histórico visual
            self.adicionar_ao_historico(temp)
            
            # Envia para rede se configurado
            if self.enviar_auto_var.get() and self.rede.pastas_compartilhadas:
                enviados, falhas, erros = self.rede.enviar_para_rede()
                self.label_rede_status.config(text=f"🌐 Rede: {enviados} enviados")
            
            if manual:
                messagebox.showinfo("Leitura Manual", f"Temperatura: {temp:.1f}°C")
                self.btn_manual.config(state=tk.NORMAL)
        else:
            if manual:
                messagebox.showerror("Erro", f"Falha na leitura: {erro}")
                self.btn_manual.config(state=tk.NORMAL)
    
    def adicionar_ao_historico(self, temp):
        agora = datetime.now()
        self.tree.insert('', 0, values=(
            len(self.tree.get_children()) + 1,
            agora.strftime('%d/%m/%Y'),
            agora.strftime('%H:%M:%S'),
            f"{temp:.1f}"
        ))
        
        # Limita a 100 itens na visualização
        if len(self.tree.get_children()) > 100:
            self.tree.delete(self.tree.get_children()[-1])
    
    def carregar_historico(self):
        self.tree.delete(*self.tree.get_children())
        
        arquivo = self.rede.pasta_pc / "dados_completos.txt"
        if arquivo.exists():
            try:
                with open(arquivo, 'r') as f:
                    linhas = f.readlines()
                    # Pega últimas 50 linhas
                    for i, linha in enumerate(reversed(linhas[-50:]), 1):
                        partes = linha.strip().split(',')
                        if len(partes) == 2:
                            data_hora, temp = partes
                            if ' ' in data_hora:
                                data, hora = data_hora.split(' ')
                            else:
                                data, hora = data_hora, ""
                            self.tree.insert('', 'end', values=(
                                i, data, hora, f"{float(temp):.1f}"
                            ))
            except Exception as e:
                print(f"Erro ao carregar histórico: {e}")
    
    def atualizar_lista_destinos(self):
        """Atualiza a lista de destinos na interface"""
        self.lista_destinos.delete(0, tk.END)
        for destino in self.rede.pastas_compartilhadas:
            self.lista_destinos.insert(tk.END, destino)
        self.atualizar_status_rede()
    
    def atualizar_lista_rede(self):
        """Atualiza lista de computadores na rede"""
        self.tree_rede.delete(*self.tree_rede.get_children())
        
        for comp in self.rede.listar_computadores_rede():
            dados = self.rede.ler_dados_pc(comp['nome'])
            temp = dados.get('temperatura', 'N/A') if dados else 'N/A'
            
            self.tree_rede.insert('', 'end', values=(
                comp['nome'], comp['ip'], comp['ultimo'], temp
            ))
    
    def atualizar_status_rede(self):
        """Atualiza o status da rede na barra e labels"""
        count = len(self.rede.pastas_compartilhadas)
        self.label_rede_status.config(text=f"🌐 Rede: {count} destinos")
        self.label_rede_info.config(
            text=f"Computador: {self.rede.nome_pc} | Destinos: {count}"
        )
    
    def exportar_historico(self):
        filename = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV", "*.csv"), ("Todos", "*.*")],
            initialfile=f"temperatura_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        )
        if filename:
            try:
                shutil.copy2(self.rede.pasta_pc / "dados_completos.txt", filename)
                messagebox.showinfo("Exportado", f"Histórico exportado para:\n{filename}")
            except Exception as e:
                messagebox.showerror("Erro", f"Falha ao exportar:\n{e}")
    
    def limpar_historico(self):
        if messagebox.askyesno("Confirmar", "Limpar todo o histórico?"):
            try:
                with open(self.rede.pasta_pc / "dados_completos.txt", 'w') as f:
                    f.write("")
                self.tree.delete(*self.tree.get_children())
                messagebox.showinfo("Histórico", "Histórico limpo!")
            except Exception as e:
                messagebox.showerror("Erro", f"Falha ao limpar:\n{e}")
    
    def salvar_configuracoes(self):
        """Salva configurações atuais"""
        try:
            # Atualiza pasta base se mudou
            nova_pasta = self.pasta_local_var.get()
            if nova_pasta != str(self.rede.pasta_base):
                self.rede = GerenciadorRede(nova_pasta)
                self.atualizar_lista_destinos()
            
            messagebox.showinfo("Configurações", "Configurações salvas com sucesso!")
        except Exception as e:
            messagebox.showerror("Erro", f"Falha ao salvar:\n{e}")
    
    def ao_fechar(self):
        self.monitorando = False
        time.sleep(0.5)  # Aguarda thread terminar
        if self.sensor_conectado:
            self.sensor.desconectar()
        self.root.destroy()


def main():
    root = tk.Tk()
    
    # Configura estilo
    style = ttk.Style()
    try:
        style.theme_use('vista')
    except:
        pass
    
    app = AplicacaoHigrometro(root)
    root.protocol("WM_DELETE_WINDOW", app.ao_fechar)
    
    # Centraliza a janela
    root.update_idletasks()
    width = root.winfo_width()
    height = root.winfo_height()
    x = (root.winfo_screenwidth() // 2) - (width // 2)
    y = (root.winfo_screenheight() // 2) - (height // 2)
    root.geometry(f'{width}x{height}+{x}+{y}')
    
    root.mainloop()

if __name__ == "__main__":
    main()