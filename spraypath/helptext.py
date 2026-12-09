"""
Explicação de cada parâmetro (aba "Ajuda" da interface). Cada entrada: (chave, (título_en, texto_en), (título_pt, texto_pt)).
As chaves coincidem com as da interface; ALIAS aponta campos parecidos para a mesma explicação.
"""

SECTIONS = [
    (("Machine", "Máquina"), [
        ("MACHINE",
         ("Machine profile", "Saved set of bed size, speeds and spray commands for one machine. Pick one to fill "
                             "those fields at once; 'Save as...' stores the current values under a name."),
         ("Perfil de máquina", "Conjunto salvo de tamanho da mesa, avanços e comandos de spray de um equipamento. "
                               "Escolha um para preencher esses campos de uma vez; 'Salvar como...' guarda os "
                               "valores atuais com um nome.")),
        ("Z_HEIGHT",
         ("Nozzle height (mm)", "Distance from the nozzle tip to the top of the substrate while spraying. A higher "
                                "nozzle gives a wider, weaker spray footprint. Must be above the substrate "
                                "thickness and above any clamp in the way."),
         ("Altura do bico (mm)", "Distância da ponta do bico ao topo do substrato durante a pulverização. Bico mais "
                                 "alto dá uma pegada mais larga e mais fraca. Deve ficar acima da espessura do "
                                 "substrato e de qualquer grampo no caminho.")),
        ("Z_SAFE",
         ("Safety height (mm)", "Z used for travel moves between regions (spray off). Keep it above clamps and "
                                "other obstacles."),
         ("Altura de segurança (mm)", "Z usado nos deslocamentos entre regiões (spray desligado). Mantenha acima de "
                                      "grampos e outros obstáculos.")),
        ("SPRAY_WIDTH",
         ("Spray width (mm)", "Diameter of the circle that holds 90% of the sprayed mass (a Gaussian spot with "
                              "σ = width ÷ 4.29). It sets how far apart lines can be. Measure it with a test line "
                              "(Tools → Calibrate spray footprint) or load a spray_model.json."),
         ("Largura do spray (mm)", "Diâmetro do círculo que contém 90% da massa pulverizada (mancha gaussiana com "
                                   "σ = largura ÷ 4,29). Define a distância possível entre linhas. Meça com uma "
                                   "linha de teste (Ferramentas → Calibrar a pegada do spray) ou carregue um "
                                   "spray_model.json.")),
    ]),
    (("Substrate", "Substrato"), [
        ("SUB_SHAPE",
         ("Shape", "Rectangle, circle, ellipse or polygon (outline loaded from a DXF, SVG or CSV file; concave "
                   "outlines become their convex hull)."),
         ("Forma", "Retângulo, círculo, elipse ou polígono (contorno lido de DXF, SVG ou CSV; contornos côncavos "
                   "viram a envoltória convexa).")),
        ("SUB_W",
         ("Width (x) / Diameter (mm)", "Size along X. For a circle it is the diameter."),
         ("Largura (x) / Diâmetro (mm)", "Tamanho em X. Para o círculo é o diâmetro.")),
        ("SUB_H",
         ("Length (y) (mm)", "Size along Y (rectangle and ellipse)."),
         ("Comprimento (y) (mm)", "Tamanho em Y (retângulo e elipse).")),
        ("SUB_T",
         ("Thickness (z) (mm)", "Substrate thickness, used to place the nozzle at the right height and for the "
                                "collision check."),
         ("Espessura (z) (mm)", "Espessura do substrato, usada para posicionar o bico na altura certa e na "
                                "verificação de colisão.")),
        ("SUB_CX",
         ("Centre X / Y (mm)", "Where the substrate centre sits on the bed. 'auto' = centre of the bed."),
         ("Centro X / Y (mm)", "Posição do centro do substrato na mesa. 'auto' = centro da mesa.")),
        ("GRID",
         ("Sample grid", "Several identical samples on the bed, sprayed in one run in serpentine order. "
                         "'Samples' is the count in X and Y; 'Pitch' is the centre-to-centre distance."),
         ("Grade de amostras", "Várias amostras idênticas na mesa, pulverizadas numa só execução em ordem "
                               "serpentina. 'Amostras' é a quantidade em X e Y; 'Distância' é a medida de centro "
                               "a centro.")),
    ]),
    (("Deposition area", "Área de deposição"), [
        ("AREA_MODE",
         ("Defined by", "Offset: the area is the substrate edge moved outwards (+) or inwards (−). Typed: you give "
                        "the area size directly."),
         ("Definida por", "Offset: a área é a borda do substrato deslocada para fora (+) ou para dentro (−). "
                          "Digitada: você informa o tamanho da área.")),
        ("OFF_X",
         ("Offset X / Y (mm)", "Distance from the substrate edge to the limit of the zigzag. Use a few mm so the "
                               "edge receives the same dose as the middle. Negative values leave an uncoated "
                               "frame. For circles and polygons it is a radial offset."),
         ("Offset X / Y (mm)", "Distância da borda do substrato ao limite do zigue-zague. Use alguns mm para que a "
                               "borda receba a mesma dose do meio. Valores negativos deixam uma moldura sem "
                               "revestimento. Em círculos e polígonos é um offset radial.")),
        ("AREA_X",
         ("Area width / length (mm)", "Size of the deposition area when 'Defined by' is Typed."),
         ("Largura / comprimento da área (mm)", "Tamanho da área de deposição quando 'Definida por' é Digitada.")),
        ("AREA_DX",
         ("Centre shift X / Y (mm)", "Moves a typed area away from the substrate centre."),
         ("Deslocamento do centro X / Y (mm)", "Afasta a área digitada do centro do substrato.")),
    ]),
    (("Path", "Percurso"), [
        ("PATTERN",
         ("Pattern", "Zigzag: parallel lines. Spiral / concentric: follow the outline (best for circles and "
                     "ellipses; use low velocity or flow compensation because the nozzle cannot keep speed on "
                     "tight curves)."),
         ("Padrão", "Zigue-zague: linhas paralelas. Espiral / concêntrico: seguem o contorno (melhores para "
                    "círculos e elipses; use velocidade baixa ou compensação de vazão, pois o bico não mantém a "
                    "velocidade em curvas fechadas).")),
        ("DIRECTIONS",
         ("Line directions", "Horizontal, vertical, diagonal '/' (45°) and diagonal '\\' (135°). Pick one or "
                             "combine them: each layer uses the next direction in turn, which averages out "
                             "stripes."),
         ("Direções das linhas", "Horizontal, vertical, diagonal '/' (45°) e diagonal '\\' (135°). Escolha uma ou "
                                 "combine: cada camada usa a direção seguinte em rodízio, o que dilui listras.")),
        ("ANGLES",
         ("Extra angles (°)", "Any other angles, comma separated, e.g. 30, 60, 120. They are added after the "
                              "selected directions."),
         ("Ângulos extras (°)", "Quaisquer outros ângulos, separados por vírgula, ex.: 30, 60, 120. São "
                                "acrescentados depois das direções marcadas.")),
        ("CENTERED_RETURN",
         ("Centred return", "The way out runs lines spaced 2×Step; the way back runs exactly between each pair of "
                            "lines already sprayed. The final pitch is still Step (for '5 mm → 2.5 mm' set "
                            "Step = 2.5). Neighbouring lines are not sprayed one right after the other, which "
                            "reduces peaks and valleys."),
         ("Retorno centralizado", "A ida percorre linhas espaçadas de 2×Passo; a volta passa exatamente entre cada "
                                  "par de linhas já pulverizadas. O passo final continua sendo o Passo (para "
                                  "'5 mm → 2,5 mm' use Passo = 2,5). Linhas vizinhas não são pulverizadas em "
                                  "seguida, o que reduz picos e vales.")),
        ("STEP",
         ("Step (mm)", "Distance between neighbouring parallel lines. Smaller = more uniform, but more time. "
                       "About spray width ÷ 2.2 gives a negligible ripple. 'Suggest step' computes it from the "
                       "allowed ripple."),
         ("Passo (mm)", "Distância entre linhas paralelas vizinhas. Menor = mais uniforme, porém mais demorado. "
                        "Cerca de largura do spray ÷ 2,2 dá ondulação desprezível. 'Sugerir passo' calcula a "
                        "partir da ondulação permitida.")),
        ("ZIGZAGS",
         ("Layers", "How many times the line set is repeated. Dose is proportional to layers ÷ velocity. Several "
                    "fast layers are usually more homogeneous than one slow layer."),
         ("Camadas", "Quantas vezes o conjunto de linhas é repetido. A dose é proporcional a camadas ÷ "
                     "velocidade. Várias camadas rápidas costumam ser mais homogêneas que uma lenta.")),
        ("SPEED",
         ("Velocity (mm/min)", "Nozzle speed while spraying. Dose is inversely proportional to it. Limited by the "
                               "machine acceleration on short segments."),
         ("Velocidade (mm/min)", "Velocidade do bico durante a pulverização. A dose é inversamente proporcional a "
                                 "ela. Limitada pela aceleração da máquina em segmentos curtos.")),
        ("INTERLEAVE",
         ("Interleave layers", "Shifts each layer by Step ÷ layers and alternates the order, so the peaks of one "
                               "layer fall on the valleys of another."),
         ("Entrelaçar camadas", "Desloca cada camada de Passo ÷ camadas e alterna a ordem, de modo que os picos de "
                                "uma camada caiam nos vales de outra.")),
        ("AUTO_MARGIN",
         ("Automatic margins / overrun", "The nozzle runs ~3σ beyond the area sides (so the edge gets full dose) "
                                         "and an extra run-up/overrun so it is already at speed when spraying "
                                         "enters the area. Leave it on."),
         ("Margens/sobrecurso automáticos", "O bico vai ~3σ além dos lados da área (para a borda receber a dose "
                                            "completa) e ganha um trecho extra de aceleração/frenagem, de modo "
                                            "que já esteja em velocidade quando o spray entra na área. Deixe "
                                            "ligado.")),
        ("MAX_RIPPLE",
         ("Max ripple per layer (%)", "Largest accepted peak-to-valley variation of one layer. Used by 'Suggest "
                                      "step' and by the ripple warning."),
         ("Ondulação máx. por camada (%)", "Maior variação pico-vale aceita em uma camada. Usada por 'Sugerir "
                                           "passo' e pelo aviso de ondulação.")),
        ("FLOW_COMP",
         ("Flow compensation (PWM)", "Where the nozzle accelerates, brakes or turns over the useful area, the "
                                     "spray power is lowered in proportion to the speed (M106 S<pwm>) so the dose "
                                     "per area stays constant. Needs a spray that responds to PWM."),
         ("Compensação de vazão (PWM)", "Onde o bico acelera, freia ou faz curva sobre a área útil, a potência do "
                                        "spray é reduzida em proporção à velocidade (M106 S<pwm>), mantendo a "
                                        "dose por área constante. Requer um spray que responda a PWM.")),
        ("PWM_MIN",
         ("Minimum PWM (/255)", "Lowest PWM value at which your nozzle still atomises well. Compensation never "
                                "goes below it."),
         ("PWM mínimo (/255)", "Menor valor de PWM em que o seu bico ainda atomiza bem. A compensação nunca "
                               "fica abaixo dele.")),
        ("ACCEL",
         ("Printer acceleration (mm/s²)", "Used to compute overrun and to simulate speed changes. Set it to the "
                                          "value configured in the firmware."),
         ("Aceleração da impressora (mm/s²)", "Usada para calcular o sobrecurso e simular as variações de "
                                              "velocidade. Informe o valor configurado no firmware.")),
    ]),
    (("Spray control", "Controle do spray"), [
        ("SPRAY_MODE",
         ("Spray ON/OFF", "Automatic: the G-code switches the spray on and off with the commands below. Manual: "
                          "you operate the spray yourself (keep-out zones then need automatic control)."),
         ("Spray LIGA/DESLIGA", "Automático: o G-code liga e desliga o spray com os comandos abaixo. Manual: você "
                                "opera o spray (as zonas proibidas passam a exigir controle automático).")),
        ("SETTLE",
         ("Settle after ON (s)", "Pause after switching the spray on so it stabilises before the nozzle moves."),
         ("Espera após ligar (s)", "Pausa após ligar o spray para que ele estabilize antes de o bico se mover.")),
        ("TEST_LINE",
         ("Test / purge line", "A line sprayed beside the substrate before the real path, to clear and stabilise "
                               "the nozzle."),
         ("Linha de teste / purga", "Linha pulverizada ao lado do substrato antes do percurso real, para "
                                    "desobstruir e estabilizar o bico.")),
        ("ZONES",
         ("Keep-out zones", "One per line: 'rect x0 y0 x1 y1', 'circle cx cy d' or 'ellipse cx cy w l'. The spray "
                            "is switched off over them. Add 'h=12' to give a clamp height, which is checked "
                            "against the nozzle height."),
         ("Zonas proibidas", "Uma por linha: 'rect x0 y0 x1 y1', 'circle cx cy d' ou 'ellipse cx cy w l'. O spray "
                             "é desligado sobre elas. Acrescente 'h=12' para informar a altura de um grampo, que é "
                             "conferida com a altura do bico.")),
    ]),
    (("Bed and G-code", "Mesa e G-code"), [
        ("BED_X",
         ("Bed width / length (mm)", "Travel limits of the machine. Moves outside them are an error."),
         ("Largura / comprimento da mesa (mm)", "Limites de curso da máquina. Movimentos fora deles são erro.")),
        ("BED_TEMP",
         ("Bed temperature (°C)", "Heated bed target; 0 = do not heat."),
         ("Temperatura da mesa (°C)", "Temperatura da mesa aquecida; 0 = não aquecer.")),
        ("FEED_Z",
         ("Z feed rate (mm/min)", "Speed of vertical moves."),
         ("Velocidade em Z (mm/min)", "Velocidade dos movimentos verticais.")),
        ("NOZ_OFF",
         ("Nozzle offset X / Y (mm)", "Position of the spray tip relative to the tool reference. The G-code "
                                      "coordinates are target − offset."),
         ("Offset do bico X / Y (mm)", "Posição da ponta do spray em relação à referência da ferramenta. As "
                                       "coordenadas do G-code são alvo − offset.")),
        ("SPRAY_CMDS",
         ("Spray ON / OFF / PWM commands", "G-code lines that switch the spray on, off and set its power. "
                                           "{pwm} is replaced by the computed value (0–255)."),
         ("Comandos de spray LIGA / DESLIGA / PWM", "Linhas de G-code que ligam, desligam e ajustam a potência do "
                                                    "spray. {pwm} é substituído pelo valor calculado (0–255).")),
        ("GCODE_EXTRA",
         ("Extra G-code", "Lines inserted at the start and at the end of the file (homing, heating, parking...)."),
         ("G-code extra", "Linhas inseridas no início e no fim do arquivo (homing, aquecimento, estacionar...).")),
    ]),
]

ALIAS = {
    "SUB_CY": "SUB_CX", "GRID_NX": "GRID", "GRID_NY": "GRID", "GRID_PX": "GRID", "GRID_PY": "GRID",
    "OFF_Y": "OFF_X", "AREA_Y": "AREA_X", "AREA_DY": "AREA_DX", "BED_Y": "BED_X",
    "NOZ_OFF_X": "NOZ_OFF", "NOZ_OFF_Y": "NOZ_OFF", "SPRAY_ON_CMD": "SPRAY_CMDS", "SPRAY_OFF_CMD": "SPRAY_CMDS",
    "SPRAY_PWM_CMD": "SPRAY_CMDS", "START_GCODE": "GCODE_EXTRA", "END_GCODE": "GCODE_EXTRA",
    "DIR_H": "DIRECTIONS", "DIR_V": "DIRECTIONS", "DIR_D1": "DIRECTIONS", "DIR_D2": "DIRECTIONS",
}

KEYS = {entry[0] for _, entries in SECTIONS for entry in entries}


def help_key(key):
    k = ALIAS.get(key, key)
    return k if k in KEYS else None
