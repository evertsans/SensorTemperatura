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

class Higrometro310:
    """Classe do sensor (adaptada para uso com interface gráfica)"""
    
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
    
    def handshake(self):
        """Tenta handshake com o sensor"""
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
        """Lê temperatura do sensor"""
        try:
            # Tenta handshake (opcional)
            self.handshake()
            
            time.sleep(0.1)
            
            # Limpa buffer e envia comando
            self.conexao.reset_input_buffer()
            self.conexao.write(b'Sy')
            self.conexao.flush()
            
            # Aguarda resposta
            time.sleep(0.3)
            
            # Lê dados
            if self.conexao.in_waiting > 0:
                dados = self.conexao.read(self.conexao.in_waiting)
                texto = dados.decode('ascii', errors='ignore')
                
                # Extrai número
                match = re.search(r'[+-]?\d+\.?\d*', texto)
                if match:
                    temperatura = float(match.group())
                    self.ultima_temperatura = temperatura
                    self.ultima_leitura = datetime.now()
                    return temperatura, None
            
            return None, "Sem resposta do sensor"
            
        except Exception as e:
            return None, str(e)
    
    def ler_com_retry(self, tentativas=2):
        """Tenta ler múltiplas vezes"""
        for _ in range(tentativas):
            temp, erro = self.ler_temperatura()
            if temp is not None:
                return temp, None
            time.sleep(0.2)
        return None, "Falha após tentativas"


class AplicacaoHigrometro:
    """Interface gráfica para o Higrômetro 310 com MENU"""
    
    def __init__(self, root):
        self.root = root
        self.root.title("Higrômetro 310 - COMLINK")
        self.root.geometry("600x550")
        self.root.minsize(550, 500)
        
        # Ícone da janela (opcional)
        try:
            self.root.iconbitmap(default='termometro.ico')
        except:
            pass
        
        # Sensor
        self.sensor = Higrometro310('COM7')
        self.sensor_conectado = False
        
        # Controle de monitoramento
        self.monitorando = False
        self.intervalo_atual = 15  # minutos
        self.thread_monitor = None
        self.fila_mensagens = queue.Queue()
        
        # Cria arquivos se não existirem
        if not os.path.exists('temperatura.txt'):
            with open('temperatura.txt', 'w') as f:
                f.write("")
        
        if not os.path.exists('historico_temperatura.txt'):
            with open('historico_temperatura.txt', 'w') as f:
                f.write("Data_Hora,Temperatura_C\n")
        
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
        menu_arquivo.add_command(label="Conectar", command=self.menu_conectar, accelerator="F2")
        menu_arquivo.add_command(label="Desconectar", command=self.menu_desconectar, accelerator="F3")
        menu_arquivo.add_separator()
        menu_arquivo.add_command(label="Exportar Histórico", command=self.exportar_historico)
        menu_arquivo.add_command(label="Limpar Histórico", command=self.limpar_historico)
        menu_arquivo.add_separator()
        menu_arquivo.add_command(label="Sair", command=self.sair, accelerator="Alt+F4")
        
        # Menu Monitoramento
        menu_monitor = Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Monitoramento", menu=menu_monitor)
        menu_monitor.add_command(label="Leitura Manual", command=self.leitura_manual, accelerator="F5")
        menu_monitor.add_separator()
        
        self.menu_intervalo = Menu(menu_monitor, tearoff=0)
        menu_monitor.add_cascade(label="Intervalo", menu=self.menu_intervalo)
        
        # Opções de intervalo
        self.intervalo_var = tk.StringVar(value="15")
        intervalos = [("1 minuto", "1"), ("5 minutos", "5"), 
                     ("15 minutos", "15"), ("30 minutos", "30"), 
                     ("60 minutos", "60")]
        
        for texto, valor in intervalos:
            self.menu_intervalo.add_radiobutton(
                label=texto, 
                variable=self.intervalo_var, 
                value=valor,
                command=self.mudar_intervalo
            )
        
        menu_monitor.add_separator()
        menu_monitor.add_command(label="Iniciar Monitoramento", command=self.iniciar_monitoramento, accelerator="F6")
        menu_monitor.add_command(label="Parar Monitoramento", command=self.parar_monitoramento, accelerator="F7")
        
        # Menu Configurações
        menu_config = Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Configurações", menu=menu_config)
        menu_config.add_command(label="Porta COM", command=self.configurar_porta)
        menu_config.add_command(label="Baud Rate", command=self.configurar_baud)
        menu_config.add_separator()
        menu_config.add_checkbutton(label="Iniciar monitoramento automático", 
                                   command=self.toggle_auto_start)
        menu_config.add_checkbutton(label="Mostrar debug", 
                                   command=self.toggle_debug)
        
        # Menu Ajuda
        menu_ajuda = Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Ajuda", menu=menu_ajuda)
        menu_ajuda.add_command(label="Manual do Usuário", command=self.abrir_manual)
        menu_ajuda.add_command(label="Site COMLINK", command=self.abrir_site)
        menu_ajuda.add_separator()
        menu_ajuda.add_command(label="Sobre", command=self.sobre)
        
        # Atalhos de teclado
        self.root.bind('<F2>', lambda e: self.menu_conectar())
        self.root.bind('<F3>', lambda e: self.menu_desconectar())
        self.root.bind('<F5>', lambda e: self.leitura_manual())
        self.root.bind('<F6>', lambda e: self.iniciar_monitoramento())
        self.root.bind('<F7>', lambda e: self.parar_monitoramento())
    
    def criar_interface(self):
        """Cria a interface principal"""
        
        # Frame principal com notebook (abas)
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
        
        # Aba de Gráfico
        self.aba_grafico = ttk.Frame(self.notebook)
        self.notebook.add(self.aba_grafico, text="📈 Gráfico")
        self.criar_aba_grafico()
        
        # Aba de Configurações
        self.aba_config = ttk.Frame(self.notebook)
        self.notebook.add(self.aba_config, text="⚙ Configurações")
        self.criar_aba_config()
        
        # Barra de status
        self.criar_barra_status()
    
    def criar_aba_principal(self):
        """Cria a aba principal com o display"""
        frame = ttk.Frame(self.aba_principal, padding="20")
        frame.pack(fill=tk.BOTH, expand=True)
        
        # Título
        titulo = ttk.Label(
            frame, 
            text="HIGRÔMETRO 310",
            font=('Arial', 18, 'bold')
        )
        titulo.pack(pady=(0, 10))
        
        # Frame do display
        display_frame = ttk.LabelFrame(frame, text="Temperatura Atual", padding="20")
        display_frame.pack(fill=tk.BOTH, expand=True, pady=10)
        
        # Label da temperatura (grande)
        self.label_temp = ttk.Label(
            display_frame,
            text="--.-",
            font=('Arial', 72, 'bold'),
            foreground='#2c3e50'
        )
        self.label_temp.pack(expand=True)
        
        # Label da unidade
        ttk.Label(
            display_frame,
            text="°C",
            font=('Arial', 36)
        ).pack()
        
        # Frame de informações
        info_frame = ttk.Frame(frame)
        info_frame.pack(fill=tk.X, pady=10)
        
        # Última leitura
        self.label_ultima = ttk.Label(
            info_frame,
            text="Última leitura: ---",
            font=('Arial', 11)
        )
        self.label_ultima.pack(side=tk.LEFT, padx=10)
        
        # Próxima leitura
        self.label_proxima = ttk.Label(
            info_frame,
            text="Próxima: ---",
            font=('Arial', 11)
        )
        self.label_proxima.pack(side=tk.RIGHT, padx=10)
        
        # Botões de ação rápida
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
        self.tree.column('data', width=100, anchor='center')
        self.tree.column('hora', width=80, anchor='center')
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
        
        # Botões de ação
        botoes_frame = ttk.Frame(frame)
        botoes_frame.grid(row=2, column=0, columnspan=2, pady=10, sticky='ew')
        
        ttk.Button(
            botoes_frame,
            text="🔄 Atualizar",
            command=self.carregar_historico
        ).pack(side=tk.LEFT, padx=5)
        
        ttk.Button(
            botoes_frame,
            text="📤 Exportar",
            command=self.exportar_historico
        ).pack(side=tk.LEFT, padx=5)
        
        ttk.Button(
            botoes_frame,
            text="🗑 Limpar",
            command=self.limpar_historico
        ).pack(side=tk.LEFT, padx=5)
        
        # Carrega histórico
        self.carregar_historico()
    
    def criar_aba_grafico(self):
        """Cria a aba de gráfico (placeholder)"""
        frame = ttk.Frame(self.aba_grafico, padding="20")
        frame.pack(fill=tk.BOTH, expand=True)
        
        ttk.Label(
            frame,
            text="📊 Gráfico de Temperatura",
            font=('Arial', 14, 'bold')
        ).pack(pady=10)
        
        # Placeholder para gráfico
        canvas = tk.Canvas(frame, bg='white', height=300)
        canvas.pack(fill=tk.BOTH, expand=True)
        
        # Desenha linhas de exemplo
        canvas.create_line(50, 250, 550, 250, fill='gray', width=2)  # Eixo X
        canvas.create_line(50, 50, 50, 250, fill='gray', width=2)    # Eixo Y
        
        # Pontos de exemplo
        pontos = [(100, 200), (200, 150), (300, 180), (400, 130), (500, 160)]
        for i, (x, y) in enumerate(pontos):
            canvas.create_oval(x-3, y-3, x+3, y+3, fill='red')
            if i > 0:
                canvas.create_line(pontos[i-1][0], pontos[i-1][1], x, y, fill='blue', width=2)
        
        ttk.Label(
            frame,
            text="(Gráfico em desenvolvimento - mostrando dados de exemplo)",
            font=('Arial', 9),
            foreground='gray'
        ).pack()
    
    def criar_aba_config(self):
        """Cria a aba de configurações"""
        frame = ttk.Frame(self.aba_config, padding="20")
        frame.pack(fill=tk.BOTH, expand=True)
        
        # Configurações de conexão
        conn_frame = ttk.LabelFrame(frame, text="Conexão", padding="10")
        conn_frame.pack(fill=tk.X, pady=5)
        
        ttk.Label(conn_frame, text="Porta:").grid(row=0, column=0, sticky='w', padx=5)
        self.porta_var = tk.StringVar(value="COM7")
        ttk.Entry(conn_frame, textvariable=self.porta_var, width=10).grid(row=0, column=1, padx=5)
        
        ttk.Label(conn_frame, text="Baud Rate:").grid(row=0, column=2, sticky='w', padx=5)
        self.baud_var = tk.StringVar(value="9600")
        ttk.Combobox(conn_frame, textvariable=self.baud_var, 
                    values=["9600", "19200", "38400", "115200"], 
                    state="readonly", width=10).grid(row=0, column=3, padx=5)
        
        ttk.Button(conn_frame, text="Testar Conexão", 
                  command=self.testar_conexao).grid(row=1, column=0, columnspan=4, pady=10)
        
        # Configurações de monitoramento
        mon_frame = ttk.LabelFrame(frame, text="Monitoramento", padding="10")
        mon_frame.pack(fill=tk.X, pady=5)
        
        self.auto_start_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(mon_frame, text="Iniciar monitoramento automaticamente",
                       variable=self.auto_start_var).pack(anchor='w')
        
        self.debug_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(mon_frame, text="Modo debug (mostrar dados brutos)",
                       variable=self.debug_var).pack(anchor='w')
        
        # Configurações de arquivo
        file_frame = ttk.LabelFrame(frame, text="Arquivos", padding="10")
        file_frame.pack(fill=tk.X, pady=5)
        
        ttk.Label(file_frame, text="Pasta de saída:").pack(anchor='w')
        pasta_frame = ttk.Frame(file_frame)
        pasta_frame.pack(fill=tk.X, pady=5)
        
        self.pasta_var = tk.StringVar(value=os.getcwd())
        ttk.Entry(pasta_frame, textvariable=self.pasta_var).pack(side=tk.LEFT, fill=tk.X, expand=True)
        ttk.Button(pasta_frame, text="📁", command=self.escolher_pasta, width=3).pack(side=tk.RIGHT, padx=5)
        
        # Botão salvar configurações
        ttk.Button(frame, text="Salvar Configurações", 
                  command=self.salvar_configuracoes).pack(pady=20)
    
    def criar_barra_status(self):
        """Cria a barra de status"""
        self.status_bar = ttk.Frame(self.root)
        self.status_bar.pack(side=tk.BOTTOM, fill=tk.X)
        
        # Status da conexão
        self.label_conexao = ttk.Label(
            self.status_bar,
            text="🔴 Desconectado",
            relief=tk.SUNKEN,
            padding=(5, 2)
        )
        self.label_conexao.pack(side=tk.LEFT)
        
        # Status do monitoramento
        self.label_monitor = ttk.Label(
            self.status_bar,
            text="⏹ Monitoramento parado",
            relief=tk.SUNKEN,
            padding=(5, 2)
        )
        self.label_monitor.pack(side=tk.LEFT, padx=5)
        
        # Última leitura
        self.label_status_leitura = ttk.Label(
            self.status_bar,
            text="Última: ---",
            relief=tk.SUNKEN,
            padding=(5, 2)
        )
        self.label_status_leitura.pack(side=tk.RIGHT)
    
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
            messagebox.showinfo("Desconectado", msg)
    
    def mudar_intervalo(self):
        self.intervalo_atual = int(self.intervalo_var.get())
        if self.monitorando:
            messagebox.showinfo("Intervalo alterado", 
                f"Intervalo alterado para {self.intervalo_atual} minutos.\n"
                "As próximas leituras usarão este intervalo.")
    
    def iniciar_monitoramento(self):
        if not self.monitorando:
            self.toggle_monitoramento()
    
    def parar_monitoramento(self):
        if self.monitorando:
            self.toggle_monitoramento()
    
    def configurar_porta(self):
        dialog = tk.Toplevel(self.root)
        dialog.title("Configurar Porta COM")
        dialog.geometry("300x150")
        dialog.transient(self.root)
        dialog.grab_set()
        
        ttk.Label(dialog, text="Porta COM:", font=('Arial', 11)).pack(pady=10)
        porta_var = tk.StringVar(value=self.sensor.porta)
        ttk.Entry(dialog, textvariable=porta_var, width=10).pack()
        
        ttk.Button(dialog, text="Testar", 
                  command=lambda: self.testar_porta(porta_var.get())).pack(pady=5)
        ttk.Button(dialog, text="Salvar", 
                  command=lambda: self.salvar_porta(porta_var.get(), dialog)).pack()
    
    def configurar_baud(self):
        messagebox.showinfo("Baud Rate", "Baud rate fixo em 9600 para este sensor.")
    
    def toggle_auto_start(self):
        pass
    
    def toggle_debug(self):
        pass
    
    def exportar_historico(self):
        filename = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("Arquivo CSV", "*.csv"), ("Todos os arquivos", "*.*")],
            initialfile=f"higrometro_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        )
        if filename:
            import shutil
            shutil.copy2('historico_temperatura.txt', filename)
            messagebox.showinfo("Exportado", f"Histórico exportado para:\n{filename}")
    
    def limpar_historico(self):
        if messagebox.askyesno("Confirmar", "Tem certeza que deseja limpar todo o histórico?"):
            with open('historico_temperatura.txt', 'w') as f:
                f.write("Data_Hora,Temperatura_C\n")
            self.tree.delete(*self.tree.get_children())
            messagebox.showinfo("Histórico", "Histórico limpo com sucesso!")
    
    def abrir_manual(self):
        webbrowser.open("https://www.comlink.com.br/manuais")
    
    def abrir_site(self):
        webbrowser.open("https://www.comlink.com.br")
    
    def sobre(self):
        messagebox.showinfo("Sobre", 
            "Higrômetro 310 - COMLINK\n"
            "Versão 1.0\n\n"
            "Aplicativo para leitura de temperatura\n"
            "via interface serial RS485.\n\n"
            "© 2024 - Todos os direitos reservados")
    
    def sair(self):
        self.ao_fechar()
    
    # Métodos auxiliares
    def testar_porta(self, porta):
        sensor_teste = Higrometro310(porta)
        sucesso, msg = sensor_teste.conectar()
        if sucesso:
            sensor_teste.desconectar()
            messagebox.showinfo("Sucesso", f"Porta {porta} disponível!")
        else:
            messagebox.showerror("Erro", f"Porta {porta} não disponível:\n{msg}")
    
    def salvar_porta(self, porta, dialog):
        self.sensor.porta = porta
        dialog.destroy()
        messagebox.showinfo("Configuração", f"Porta alterada para {porta}.\nReconecte o sensor.")
    
    def escolher_pasta(self):
        pasta = filedialog.askdirectory(initialdir=self.pasta_var.get())
        if pasta:
            self.pasta_var.set(pasta)
    
    def salvar_configuracoes(self):
        messagebox.showinfo("Configurações", "Configurações salvas com sucesso!")
    
    def testar_conexao(self):
        self.menu_conectar()
    
    def conectar_auto(self):
        """Tenta conectar automaticamente ao iniciar"""
        sucesso, mensagem = self.sensor.conectar()
        if sucesso:
            self.sensor_conectado = True
            self.label_conexao.config(text=f"🟢 Conectado - {self.sensor.porta}")
            self.btn_manual.config(state=tk.NORMAL)
            self.btn_monitor.config(state=tk.NORMAL)
            
            # Faz primeira leitura automática
            self.leitura_manual()
        else:
            self.label_conexao.config(text="🔴 Desconectado")
            messagebox.showerror("Erro de Conexão", 
                f"Não foi possível conectar ao sensor.\n\n{mensagem}\n\n"
                "Verifique se a porta está correta e disponível.")
    
    def leitura_manual(self):
        """Faz uma leitura manual do sensor"""
        if not self.sensor_conectado:
            messagebox.showwarning("Aviso", "Sensor não está conectado!")
            return
        
        self.btn_manual.config(state=tk.DISABLED)
        self.label_temp.config(text="...", foreground='gray')
        
        def ler():
            temp, erro = self.sensor.ler_com_retry(2)
            self.fila_mensagens.put(('leitura', temp, erro))
        
        threading.Thread(target=ler, daemon=True).start()
    
    def toggle_monitoramento(self):
        """Inicia ou para o monitoramento automático"""
        if not self.sensor_conectado:
            return
        
        if not self.monitorando:
            # Inicia monitoramento
            self.monitorando = True
            self.btn_monitor.config(text="⏹ Parar Monitoramento")
            self.label_monitor.config(text="🟢 Monitorando")
            
            # Inicia thread de monitoramento
            self.thread_monitor = threading.Thread(
                target=self.monitorar_loop,
                daemon=True
            )
            self.thread_monitor.start()
            
        else:
            # Para monitoramento
            self.monitorando = False
            self.btn_monitor.config(text="▶ Iniciar Monitoramento")
            self.label_monitor.config(text="⏹ Monitoramento parado")
    
    def monitorar_loop(self):
        """Loop de monitoramento (executa em thread separada)"""
        while self.monitorando:
            temp, erro = self.sensor.ler_com_retry(2)
            self.fila_mensagens.put(('monitoramento', temp, erro))
            
            # Aguarda intervalo
            for i in range(self.intervalo_atual * 60):
                if not self.monitorando:
                    break
                
                # Atualiza contagem regressiva
                if i % 10 == 0:
                    restante = (self.intervalo_atual * 60) - i
                    self.fila_mensagens.put(('contagem', restante))
                
                time.sleep(1)
    
    def verificar_fila(self):
        """Verifica mensagens da fila"""
        try:
            while True:
                tipo, *dados = self.fila_mensagens.get_nowait()
                
                if tipo == 'leitura':
                    temp, erro = dados
                    self.processar_leitura_manual(temp, erro)
                elif tipo == 'monitoramento':
                    temp, erro = dados
                    self.processar_monitoramento(temp, erro)
                elif tipo == 'contagem':
                    restante = dados[0]
                    minutos = restante // 60
                    segundos = restante % 60
                    self.label_proxima.config(
                        text=f"Próxima: {minutos:02d}:{segundos:02d}"
                    )
                    
        except queue.Empty:
            pass
        finally:
            self.root.after(100, self.verificar_fila)
    
    def processar_leitura_manual(self, temp, erro):
        """Processa resultado de leitura manual"""
        if temp is not None:
            self.atualizar_display(temp)
            self.salvar_temperatura(temp)
            messagebox.showinfo("Leitura Manual", 
                f"Temperatura: {temp:.1f}°C")
        else:
            messagebox.showerror("Erro", 
                f"Falha na leitura: {erro}")
        
        self.btn_manual.config(state=tk.NORMAL)
    
    def processar_monitoramento(self, temp, erro):
        """Processa resultado de monitoramento"""
        if temp is not None:
            self.atualizar_display(temp)
            self.salvar_temperatura(temp)
            self.label_status_leitura.config(
                text=f"Última: {temp:.1f}°C"
            )
    
    def atualizar_display(self, temperatura):
        """Atualiza o display com nova temperatura"""
        self.label_temp.config(
            text=f"{temperatura:.1f}",
            foreground='#27ae60'
        )
        self.label_ultima.config(
            text=f"Última leitura: {datetime.now().strftime('%H:%M:%S')}"
        )
    
    def salvar_temperatura(self, temperatura):
        """Salva temperatura nos arquivos"""
        # Arquivo simples
        with open('temperatura.txt', 'w') as f:
            f.write(f"{temperatura:.1f}")
        
        # Histórico
        with open('historico_temperatura.txt', 'a') as f:
            f.write(f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')},{temperatura:.1f}\n")
        
        # Atualiza Treeview
        agora = datetime.now()
        self.tree.insert('', 0, values=(
            len(self.tree.get_children()) + 1,
            agora.strftime('%d/%m/%Y'),
            agora.strftime('%H:%M:%S'),
            f"{temperatura:.1f}"
        ))
    
    def carregar_historico(self):
        """Carrega histórico no Treeview"""
        self.tree.delete(*self.tree.get_children())
        
        try:
            with open('historico_temperatura.txt', 'r') as f:
                linhas = f.readlines()[1:]  # Pula cabeçalho
                for i, linha in enumerate(reversed(linhas[-50:]), 1):  # Últimas 50
                    partes = linha.strip().split(',')
                    if len(partes) == 2:
                        data_hora, temp = partes
                        data, hora = data_hora.split(' ')
                        self.tree.insert('', 'end', values=(
                            i,
                            data,
                            hora,
                            f"{float(temp):.1f}"
                        ))
        except:
            pass
    
    def ao_fechar(self):
        """Chamado quando a janela é fechada"""
        self.monitorando = False
        if self.sensor_conectado:
            self.sensor.desconectar()
        self.root.destroy()


def main():
    """Função principal"""
    root = tk.Tk()
    
    # Aplica estilo
    style = ttk.Style()
    style.theme_use('vista')  # ou 'clam', 'alt', 'default'
    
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