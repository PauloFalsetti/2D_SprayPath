"""Dicionários de tradução (ver i18n.py)."""
import re

# ---------------------------------------------------------------- inglês -> português
PT = {
    "%d vertices loaded": "%d vértices carregados",
    "(custom)": "(personalizado)",
    "(gaussian from width)": "(gaussiana a partir da largura)",
    "(none)": "(nenhum)",
    "About the software": "Sobre o software",
    "Analyze G-code file...": "Analisar arquivo G-code...",
    "Animate": "Animar",
    "Animate path": "Animar percurso",
    "Animate path...": "Animar percurso...",
    "Any other angle(s), comma separated, e.g. 30, 60, 120. They are added after the selected directions.":
        "Outros ângulos, separados por vírgula (ex.: 30, 60, 120). São acrescentados depois das direções marcadas.",
    "Apply selected": "Aplicar selecionado",
    "Area length (y)": "Comprimento da área (y)",
    "Area width (x) / Diameter": "Largura da área (x) / Diâmetro",
    "Automatic margins / overrun (uniform edges)": "Margens/sobrecurso automáticos (bordas uniformes)",
    "Bed": "Mesa",
    "Browse...": "Procurar...",
    "CV (%)": "CV (%)",
    "Calculate a plan first.": "Calcule um plano primeiro.",
    "Calibrate spray footprint": "Calibrar a pegada do spray",
    "Calibrate spray footprint...": "Calibrar a pegada do spray...",
    "Centre X": "Centro X",
    "Centre Y": "Centro Y",
    "Centre shift X": "Deslocamento do centro X",
    "Centre shift Y": "Deslocamento do centro Y",
    "Centred return": "Retorno centralizado",
    "Centred return (fill between passed lines)": "Retorno centralizado (preenche entre linhas já passadas)",
    "Circle": "Círculo",
    "Close": "Fechar",
    "Compare": "Comparar",
    "Compare with measurement": "Comparar com medição",
    "Compare with measurement...": "Comparar com medição...",
    "Compensate acceleration with spray power (PWM)": "Compensar aceleração com a potência do spray (PWM)",
    "Computing frames...": "Calculando quadros...",
    "Concentric contours": "Contornos concêntricos",
    "Continuous (M106 once)": "Contínuo (M106 uma vez)",
    "Could not read the model": "Não foi possível ler o modelo",
    "Could not read the preset": "Não foi possível ler o preset",
    "Defined by": "Definida por",
    "Delete": "Excluir",
    "Deposition": "Deposição",
    "Deposition area": "Área de deposição",
    "Deposition area (zigzag limit)": "Área de deposição (limite do zigue-zague)",
    "Diagonal  ( / )  left → right": "Diagonal  ( / )  esquerda → direita",
    "Diagonal  ( \\ )  right → left": "Diagonal  ( \\ )  direita → esquerda",
    "Distance from the substrate edge to the limit of the zigzag in X. For a circle or polygon this is the "
    "radial offset.":
        "Distância da borda do substrato até o limite do zigue-zague em X. Para círculo ou polígono é o offset radial.",
    "Done.": "Concluído.",
    "Dose profiles": "Perfis de dose",
    "Ellipse": "Elipse",
    "Error": "Erro",
    "Estimated time": "Tempo estimado",
    "Extra G-code at end:": "G-code extra no fim:",
    "Extra G-code at start:": "G-code extra no início:",
    "Extra angles (°)": "Ângulos extras (°)",
    "File": "Arquivo",
    "Fit": "Ajustar",
    "G-code saved to": "G-code salvo em",
    "Gaussian fit": "Ajuste gaussiano",
    "Generate G-code": "Gerar G-code",
    "Generate G-code...": "Gerar G-code...",
    "Generate anyway?": "Gerar mesmo assim?",
    "Goal": "Objetivo",
    "Help": "Ajuda",
    "Horizontal  ( — )": "Horizontal  ( — )",
    "Include test / purge line": "Incluir linha de teste / purga",
    "Interleave layers (offset Δ/m, alternate order)": "Entrelaçar camadas (deslocamento Δ/m, ordem alternada)",
    "Invalid number in field": "Número inválido no campo",
    "Invert values (dark = more material)": "Inverter valores (escuro = mais material)",
    "Keep-out zone": "Zona proibida",
    "Keep-out zones": "Zonas proibidas",
    "Language": "Idioma",
    "Layers": "Camadas",
    "Layers (repetitions)": "Camadas (repetições)",
    "Layers cycle through the selected directions in this order.":
        "As camadas percorrem as direções marcadas nesta ordem.",
    "Length (y)": "Comprimento (y)",
    "Line directions (zigzag; pick one or combine):": "Direções das linhas (zigue-zague; escolha uma ou combine):",
    "Load a file to define the outline": "Carregue um arquivo para definir o contorno",
    "Load parameters": "Carregar parâmetros",
    "Load parameters...": "Carregar parâmetros...",
    "Load shape file (DXF/SVG/CSV)": "Carregar contorno (DXF/SVG/CSV)",
    "Load spray_model.json": "Carregar spray_model.json",
    "Load the measured deposition map (matrix CSV/NPY, image PNG/TIF or x,y,value columns). For matrices and "
    "images give the physical extent in mm. Both maps are normalised by their mean inside the deposition area.":
        "Carregue o mapa de deposição medido (matriz CSV/NPY, imagem PNG/TIF ou colunas x,y,valor). Para matrizes "
        "e imagens informe a extensão física em mm. Os dois mapas são normalizados pela média dentro da área de "
        "deposição.",
    "Machine / G-code": "Máquina / G-code",
    "Machine profile": "Perfil de máquina",
    "Manual (no M106/M107)": "Manual (sem M106/M107)",
    "Max layers": "Máx. de camadas",
    "Max ripple per layer": "Ondulação máx. por camada",
    "Max time (min, optional)": "Tempo máx. (min, opcional)",
    "Max velocity (mm/min)": "Velocidade máx. (mm/min)",
    "Mean dose / thickness": "Dose média / espessura",
    "Measured": "Medido",
    "Min velocity (mm/min)": "Velocidade mín. (mm/min)",
    "Minimum PWM": "PWM mínimo",
    "No combination met the constraints.": "Nenhuma combinação atendeu às restrições.",
    "None (keep velocity and layers)": "Nenhum (manter velocidade e camadas)",
    "Nozzle": "Bico",
    "Nozzle height": "Altura do bico",
    "Nozzle offset X": "Offset do bico X",
    "Nozzle offset Y": "Offset do bico Y",
    "Offset X (each side)": "Offset X (cada lado)",
    "Offset Y (each side)": "Offset Y (cada lado)",
    "Offset from substrate edge": "Offset a partir da borda do substrato",
    "Offset: area = substrate edge moved outwards (+) or inwards (−) by X/Y.\nTyped: type the area size (and, "
    "optionally, shift its centre).":
        "Offset: área = borda do substrato deslocada para fora (+) ou para dentro (−) de X/Y.\nDigitada: digite o "
        "tamanho da área (e, se quiser, desloque o centro).",
    "One per line: rect x0 y0 x1 y1 | circle cx cy d | ellipse cx cy w l. Add h=12 for a clamp height.":
        "Uma por linha: rect x0 y0 x1 y1 | circle cx cy d | ellipse cx cy w l. Acrescente h=12 para a altura "
        "de um grampo.",
    "Optimize parameters": "Otimizar parâmetros",
    "Optimize parameters...": "Otimizar parâmetros...",
    "Optimizing...": "Otimizando...",
    "Parameters saved.": "Parâmetros salvos.",
    "Pass": "Passada",
    "Pass diagonal /": "Passada diagonal /",
    "Pass diagonal \\": "Passada diagonal \\",
    "Pass horizontal": "Passada horizontal",
    "Pass vertical": "Passada vertical",
    "Path animation": "Animação do percurso",
    "Path pattern": "Padrão de percurso",
    "Pattern": "Padrão",
    "Pause": "Pausar",
    "Per pass (M106/M107)": "Por passada (M106/M107)",
    "Pitch X (centre to centre)": "Distância X (centro a centro)",
    "Pitch Y (centre to centre)": "Distância Y (centro a centro)",
    "Plan": "Plano",
    "Play": "Reproduzir",
    "Polygon (from file)": "Polígono (de arquivo)",
    "Position of the spray tip relative to the tool reference (the G-code coordinates are target − offset).":
        "Posição da ponta do spray em relação à referência da ferramenta (as coordenadas do G-code são alvo − offset).",
    "Position of the substrate centre on the bed. 'auto' = bed centre.":
        "Posição do centro do substrato na mesa. 'auto' = centro da mesa.",
    "Pre-flight check failed": "Verificação pré-voo falhou",
    "Printer acceleration": "Aceleração da impressora",
    "Profile name:": "Nome do perfil:",
    "Quit": "Sair",
    "Recent parameters": "Parâmetros recentes",
    "Rectangle": "Retângulo",
    "Remove calibration": "Remover calibração",
    "Run": "Executar",
    "Safe height": "Altura de segurança",
    "Safety height": "Altura de segurança",
    "Sample #": "Amostra nº",
    "Sample grid": "Grade de amostras",
    "Samples in X": "Amostras em X",
    "Samples in Y": "Amostras em Y",
    "Save as...": "Salvar como...",
    "Save parameters": "Salvar parâmetros",
    "Save parameters...": "Salvar parâmetros...",
    "Settle after ON": "Espera após ligar",
    "Several identical samples on the bed, sprayed in one run (serpentine order). Centred on the substrate "
    "position.":
        "Várias amostras idênticas na mesa, pulverizadas numa só execução (ordem serpentina). Centradas na "
        "posição do substrato.",
    "Shape": "Forma",
    "Side view - plane x-z": "Vista lateral - plano x-z",
    "Simulated": "Simulado",
    "Simulated deposition": "Deposição simulada",
    "Simulated − measured": "Simulado − medido",
    "Simulation failed": "Falha ao simular",
    "Spiral": "Espiral",
    "Spray": "Spray",
    "Spray ON (outside area)": "Spray LIGADO (fora da área)",
    "Spray ON/OFF": "Spray LIGA/DESLIGA",
    "Spray a single straight line at a known velocity, measure the transverse profile (CSV: position in mm, "
    "value) and load it here. A Gaussian is fitted to get the footprint width and the deposition rate.":
        "Pulverize uma única linha reta a velocidade conhecida, meça o perfil transversal (CSV: posição em mm, "
        "valor) e carregue aqui. Uma gaussiana é ajustada para obter a largura da pegada e a taxa de deposição.",
    "Spray control": "Controle do spray",
    "Spray footprint": "Pegada do spray",
    "Spray is switched OFF inside these zones:": "O spray é DESLIGADO dentro destas zonas:",
    "Spray movement - plane x-y": "Movimento do spray - plano x-y",
    "Spray width (90% mass)": "Largura do spray (90% da massa)",
    "Step": "Passo",
    "Step (mm)": "Passo (mm)",
    "Step for ripple ≤ %g%% in EACH layer: %.2f mm\nWith interleaving (%d layer(s) per direction) the summed "
    "layers reach the same ripple with a step up to %.2f mm.\n\nUse %.2f mm?":
        "Passo para ondulação ≤ %g%% em CADA camada: %.2f mm\nCom entrelaçamento (%d camada(s) por direção) a "
        "soma das camadas atinge a mesma ondulação com passo de até %.2f mm.\n\nUsar %.2f mm?",
    "Step for ripple ≤ %g%%: %.2f mm\n\nUse this value?": "Passo para ondulação ≤ %g%%: %.2f mm\n\nUsar este valor?",
    "Step suggestion": "Sugestão de passo",
    "Substrate": "Substrato",
    "Substrate boundaries": "Contorno do substrato",
    "Substrate thickness": "Espessura do substrato",
    "Success": "Sucesso",
    "Suggest step from spray": "Sugerir passo a partir do spray",
    "Target dose (model units)": "Dose-alvo (unidades do modelo)",
    "Target thickness (µm)": "Espessura-alvo (µm)",
    "Target value": "Valor-alvo",
    "Temperature (0 = off)": "Temperatura (0 = desligada)",
    "Test line": "Linha de teste",
    "The file has M106/M107.\nConsider the spray ON all the time (manual switching)?":
        "O arquivo tem M106/M107.\nConsiderar o spray ligado o tempo todo (acionamento manual)?",
    "The zigzag goes forward with lines spaced 2×Step; the return pass runs exactly in the middle of each pair "
    "of lines already sprayed. The final pitch is still Step, but neighbouring lines are not sprayed one right "
    "after the other, which reduces peaks and valleys.":
        "O zigue-zague vai com linhas espaçadas de 2×Passo; a volta passa exatamente no centro de cada par de "
        "linhas já pulverizadas. O passo final continua sendo o Passo, mas linhas vizinhas não são pulverizadas "
        "em sequência, o que reduz picos e vales.",
    "Thickness (z)": "Espessura (z)",
    "Time (min)": "Tempo (min)",
    "Tools": "Ferramentas",
    "Travel (spray OFF)": "Deslocamento (spray DESLIGADO)",
    "Tries several steps, layers and (with a target) velocities, simulates each one and ranks them by predicted "
    "non-uniformity (CV). Pick a row and press Apply.":
        "Testa vários passos, camadas e (com um alvo) velocidades, simula cada um e os classifica pela "
        "não-uniformidade prevista (CV). Escolha uma linha e clique em Aplicar.",
    "Typed dimensions": "Dimensões digitadas",
    "Update preview": "Atualizar gráfico",
    "Use this footprint": "Usar esta pegada",
    "Use width": "Usar largura",
    "Velocity": "Velocidade",
    "Velocity (mm/min)": "Velocidade (mm/min)",
    "Velocity of the test line (mm/min)": "Velocidade da linha de teste (mm/min)",
    "Vertical  ( | )": "Vertical  ( | )",
    "Warnings": "Avisos",
    "Where the nozzle is still accelerating, braking or turning over the useful area, the spray power is "
    "reduced in proportion to the speed (M106 S<pwm>), so the dose per area stays constant. Needs a spray that "
    "responds to PWM.":
        "Onde o bico ainda acelera, freia ou faz curvas sobre a área útil, a potência do spray é reduzida "
        "proporcionalmente à velocidade (M106 S<pwm>), mantendo a dose por área constante. Exige um spray que "
        "responda a PWM.",
    "Width (x)": "Largura (x)",
    "Width (x) / Diameter": "Largura (x) / Diâmetro",
    "Z feed rate": "Velocidade em Z",
    "Zigzag": "Zigue-zague",
    "Zigzag: parallel lines. Spiral / concentric contours: follow the outline (best for circles and ellipses; "
    "use low velocity or flow compensation).":
        "Zigue-zague: linhas paralelas. Espiral / contornos concêntricos: seguem o contorno (melhores para "
        "círculos e elipses; use velocidade baixa ou compensação de vazão).",
    "along X (y = centre)": "ao longo de X (y = centro)",
    "along Y (x = centre)": "ao longo de Y (x = centro)",
    "area": "área",
    "calibrated": "calibrada",
    "circle": "círculo", "concentric": "concêntrico", "ellipse": "elipse", "polygon": "polígono",
    "spiral": "espiral", "rect": "retângulo",
    "distance from substrate centre (mm)": "distância ao centro do substrato (mm)",
    "dose": "dose",
    "dose / mean": "dose / média",
    "margins": "margens",
    "mass": "massa",
    "max error": "erro máx.",
    "mean": "média",
    "measured": "medido",
    "no": "não",
    "overrun": "sobrecurso",
    "position (mm)": "posição (mm)",
    "ripple/layer": "ondulação/camada",
    "side": "lateral",
    "worst of": "pior de",
    "yes": "sim",
    # --- verificações e erros (inglês) ---
    "Select at least one line direction.": "Selecione ao menos uma direção das linhas.",
    "Step, velocity and number of layers must be positive.":
        "Passo, velocidade e número de camadas devem ser positivos.",
    "Nozzle height must be greater than or equal to the safety height.":
        "A altura do bico deve ser maior ou igual à altura de segurança.",
    "The substrate dimensions must be positive.": "As dimensões do substrato devem ser positivas.",
    "The sample grid needs at least 1 × 1 samples.": "A grade precisa de ao menos 1 × 1 amostra.",
    "The deposition area is larger than the available bed.": "A área de deposição é maior que a mesa disponível.",
    "The deposition area has zero or negative size (check the offsets).":
        "A área de deposição tem tamanho zero ou negativo (verifique os offsets).",
    "Load a shape file (DXF, SVG or CSV) for the polygon substrate.":
        "Carregue um arquivo de contorno (DXF, SVG ou CSV) para o substrato poligonal.",
    "The deposition area is smaller than the substrate: its edges get less coating.":
        "A área de deposição é menor que o substrato: as bordas recebem menos material.",
    "Keep-out zones need automatic spray control (M106/M107).":
        "As zonas proibidas exigem controle automático do spray (M106/M107).",
    "Acceleration compensation only applies to zigzag without keep-out zones and needs a PWM command.":
        "A compensação de vazão precisa de um comando PWM e de spray automático.",
    "Spiral/concentric on rectangles slow down in the corners (extra dose there); they work best on circles "
    "and ellipses.":
        "Espiral/concêntrico em retângulos desacelera nos cantos (dose extra ali); funcionam melhor em círculos "
        "e elipses.",
    "The measurement does not overlap the region of interest.": "A medição não cobre a região de interesse.",
    "The physical extent (x0, y0, x1, y1) is required for matrices and images.":
        "A extensão física (x0, y0, x1, y1) é necessária para matrizes e imagens.",
    "The profile needs at least 6 points (position, value).": "O perfil precisa de ao menos 6 pontos (posição, valor).",
    "The speed must be positive.": "A velocidade deve ser positiva.",
    "A thickness target needs a calibrated spray model (k and film density). Use a target dose instead.":
        "Um alvo de espessura exige um modelo de spray calibrado (k e densidade do filme). Use uma dose-alvo.",
    "The outline is not convex: it was replaced by its convex hull.":
        "O contorno não é convexo: foi substituído pela sua envoltória convexa.",
    "Shape": "Forma",
    # --- mensagens do núcleo (já em português) permanecem iguais em português ---
}

PT.update({
    "Explain this parameter": "Explicar este parâmetro",
    "mm": "mm",
    "Zoom vertical axis (show ripple)": "Ampliar eixo vertical (mostrar ondulação)",
    "Hidden advanced settings keep their values and are still applied.":
        "As configurações avançadas ocultas mantêm seus valores e continuam valendo.",
    "Show advanced settings": "Mostrar configurações avançadas",
    "Path and nozzle height": "Percurso e altura do bico",
    "Layers shown:": "Camadas exibidas:",
    "Density map": "Mapa de densidade",
    "Film cross-section": "Corte do filme",
    "Cut along X at Y =": "Corte ao longo de X em Y =",
    "Cut along Y at X =": "Corte ao longo de Y em X =",
    "('auto' = substrate centre)": "('auto' = centro do substrato)",
    "Parameter help": "Ajuda dos parâmetros",
    "Click the “?” next to a parameter to jump to its explanation here.":
        "Clique no “?” ao lado de um parâmetro para ir direto à explicação aqui.",
    "showing layers 1–%d of %d": "mostrando as camadas 1–%d de %d",
    "showing all %d layers": "mostrando todas as %d camadas",
    "Spray movement - plane x-y (whole bed)": "Movimento do spray - plano x-y (mesa inteira)",
    "Nozzle height profile - plane x-z": "Perfil de altura do bico - plano x-z",
    "film thickness (µm)": "espessura do filme (µm)",
    "dose / mean dose": "dose / dose média",
    "film (predicted)": "filme (previsto)",
    "substrate edges": "bordas do substrato",
    "on the substrate": "sobre o substrato",
    "position along": "posição ao longo de",
    "Film topography - cross-sections": "Topografia do filme - cortes",
})

PT_RE = [
    (re.compile(r"(\d+) move\(s\) leave the machine travel range \(0–(\S+) × 0–(\S+) mm\) after the nozzle offset\. "
                r"Move the substrate or reduce the area\."),
     lambda n, bx, by: f"{n} movimento(s) saem do curso da máquina (0–{bx} × 0–{by} mm) após o offset do bico. "
                       "Mova o substrato ou reduza a área."),
    (re.compile(r"Nozzle height \((\S+) mm\) is not above the substrate top \((\S+) mm\): the nozzle would hit "
                r"the substrate\."),
     lambda h, t: f"A altura do bico ({h} mm) não está acima do topo do substrato ({t} mm): o bico bateria no "
                  "substrato."),
    (re.compile(r"Only (\S+) mm between nozzle and substrate top\."),
     lambda c: f"Apenas {c} mm entre o bico e o topo do substrato."),
    (re.compile(r"Safety height \((\S+) mm\) is below the substrate top \((\S+) mm\)\."),
     lambda z, t: f"A altura de segurança ({z} mm) está abaixo do topo do substrato ({t} mm)."),
    (re.compile(r"Keep-out zone (\d+) overlaps a deposition area: that part stays uncoated\."),
     lambda k: f"A zona proibida {k} sobrepõe uma área de deposição: essa parte fica sem revestimento."),
    (re.compile(r"Obstacle (\d+) \(height (\S+) mm\) is crossed by (\d+) move\(s\) at nozzle height (\S+) mm: "
                r"collision\."),
     lambda k, h, n, z: f"O obstáculo {k} (altura {h} mm) é cruzado por {n} movimento(s) na altura do bico "
                        f"{z} mm: colisão."),
    (re.compile(r"Samples (\d+) and (\d+) are closer than the spray margin \((\S+) mm\): overspray between them\."),
     lambda a, b, m: f"As amostras {a} e {b} estão mais próximas que a margem do spray ({m} mm): "
                     "há sobrepulverização entre elas."),
    (re.compile(r"Predicted non-uniformity is high \(CV = (\S+)%\)\. Reduce the step, add layers or enable "
                r"interleaving\."),
     lambda cv: f"A não-uniformidade prevista é alta (CV = {cv}%). Reduza o passo, acrescente camadas ou ative "
                "o entrelaçamento."),
    (re.compile(r"Predicted CV = (\S+)% \(above 2%\)\."), lambda cv: f"CV previsto = {cv}% (acima de 2%)."),
    (re.compile(r"Spiral/concentric: at (\S+) mm/min and (\S+) mm/s² the nozzle cannot follow curves tighter than "
                r"R ≈ (\S+) mm at full speed, so the centre is over-sprayed\. Use ≤ (\S+) mm/min or a larger area\."),
     lambda v, a, r, vm: f"Espiral/concêntrico: a {v} mm/min e {a} mm/s² o bico não acompanha curvas mais "
                         f"fechadas que R ≈ {r} mm na velocidade plena, então o centro recebe excesso. Use "
                         f"≤ {vm} mm/min ou uma área maior."),
    (re.compile(r"The G-code has (\d+) lines; some firmwares struggle with that\."),
     lambda n: f"O G-code tem {n} linhas; alguns firmwares têm dificuldade com isso."),
    (re.compile(r"Estimated time is (\S+) min\."), lambda t: f"O tempo estimado é {t} min."),
    (re.compile(r"Keep-out zone, line (\d+): could not understand '(.*)'\."),
     lambda n, s: f"Zona proibida, linha {n}: não foi possível entender '{s}'."),
    (re.compile(r"unknown (.*): (.*)"), lambda a, b: f"{a} desconhecido(a): {b}"),
]

# ---------------------------------------------------------------- português (núcleo) -> inglês
EN = {
    "O raster com margens ultrapassa a mesa e foi recortado: a homogeneidade nas bordas recortadas fica reduzida.":
        "The raster with margins goes beyond the bed and was clipped: uniformity at the clipped edges is reduced.",
    "Sobrecurso menor que a margem lateral: as curvas ficam perto do alvo.":
        "Overrun is smaller than the side margin: the turns happen close to the target.",
    "Zonas proibidas são ignoradas no modo de spray manual.": "Keep-out zones are ignored in manual spray mode.",
    "No modo manual o spray fica ligado também entre as amostras.":
        "In manual mode the spray also stays on between samples.",
    "Sem espaço na mesa para a linha de teste abaixo do raster.":
        "No room on the bed for the test line below the raster.",
    "Algum passo lateral atravessa a área-alvo com spray ligado: aumente o sobrecurso (ou ative as margens "
    "automáticas).":
        "A step-over crosses the target area with the spray on: increase the overrun (or enable automatic margins).",
    "nenhuma passada cabe na mesa; verifique a posição e o tamanho da área":
        "no pass fits on the bed; check the position and size of the area",
    "passo, velocidade e número de camadas devem ser positivos": "step, velocity and number of layers must be positive",
    "área-alvo deve ter dimensões positivas": "the target area must have positive dimensions",
    "escolha ao menos uma orientação de linhas": "select at least one line direction",
}
EN_RE = [
    (re.compile(r"gaussiana calibrada"), "calibrated Gaussian"),
    (re.compile(r"gaussiana, largura"), "Gaussian, width"),
    (re.compile(r"altura (\S+) mm fora da faixa medida"), r"height \1 mm outside the measured range"),
    (re.compile(r"orientação desconhecida"), "unknown direction"),
]
