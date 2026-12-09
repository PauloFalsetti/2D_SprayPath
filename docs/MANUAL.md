# Manual do usuário — 2D SprayPath 15

Este manual ensina, passo a passo, a planejar o percurso de um bico de spray sobre um substrato, conferir a uniformidade da deposição na tela e gerar o G-code para a impressora/robô. Todos os exemplos têm um arquivo pronto em [`examples/`](../examples) que você pode carregar com **Arquivo → Carregar parâmetros...**.

> Os valores de uniformidade (CV) e tempos citados são os calculados pelo próprio programa para cada exemplo, com o modelo padrão de spray. Em um equipamento real, calibre a pegada do spray (seção 8.2) antes de confiar nos números.

## Sumário

1. [Conceitos básicos](#1-conceitos-básicos)
2. [Instalação e execução](#2-instalação-e-execução)
3. [Visão geral da interface](#3-visão-geral-da-interface)
4. [Primeiro G-code em 6 passos](#4-primeiro-g-code-em-6-passos)
5. [Referência dos campos](#5-referência-dos-campos)
6. [Exemplos práticos](#6-exemplos-práticos)
7. [Verificações automáticas (preflight)](#7-verificações-automáticas-preflight)
8. [Ferramentas](#8-ferramentas)
9. [Perfis, parâmetros salvos e idioma](#9-perfis-parâmetros-salvos-e-idioma)
10. [Boas práticas e perguntas frequentes](#10-boas-práticas-e-perguntas-frequentes)
11. [Glossário](#11-glossário)
12. [Linha de comando e desenvolvimento](#12-linha-de-comando-e-desenvolvimento)

---

## 1. Conceitos básicos

**O que o programa faz.** Você descreve o substrato (retângulo, círculo, elipse ou polígono), a região onde quer depositar material e o padrão de linhas. O programa calcula o percurso do bico, simula a *dose* depositada em cada ponto e gera o G-code.

**Pegada do spray.** O jato deposita material com perfil aproximadamente gaussiano. A *largura do spray* é a largura que contém 90% da massa. Uma passada isolada deixa um "morro" de material; passadas vizinhas se somam.

**Passo (Δ).** Distância entre linhas paralelas. Passo pequeno em relação à largura do spray → ondulação baixa. O padrão ~ *largura ÷ 2,2* (2,25 mm para 5 mm) deixa a ondulação desprezível.

**Dose.** Proporcional à vazão e inversamente proporcional à velocidade e ao passo (`dose ∝ Q / (v·Δ)`). Dobrar a velocidade reduz a dose pela metade; mais camadas aumentam a dose.

**Camadas (repetições).** Quantas vezes o conjunto de linhas é repetido. Mais camadas com velocidade maior costumam dar filmes mais homogêneos que uma única passada lenta, porque as imperfeições se médiam.

**Margem e sobrecurso.** Nas bordas, o bico precisa ir além da área para que a borda receba a mesma dose do miolo (cerca de 3σ) e para que a aceleração termine antes de o spray entrar na área. O programa calcula isso sozinho (*margens/sobrecurso automáticos*).

**CV (coeficiente de variação).** Desvio-padrão ÷ média da dose dentro da área de deposição. É o indicador de uniformidade: **menor é melhor**. Como referência, abaixo de 1% é excelente, até 5% é bom, acima de 5% o programa emite um aviso.

**Retorno centralizado.** Modo de zigue-zague em que a passada de volta cai exatamente no centro entre duas linhas já feitas (veja o exemplo 6.6). Evita vales e picos grandes de deposição.

---

## 2. Instalação e execução

### 2.1 Executável (recomendado para o laboratório)

Baixe o arquivo da sua plataforma na página **Releases** do repositório:

| Sistema | Arquivo |
|---|---|
| Windows | `SprayPath-Setup-windows.exe` (instalador) ou `SprayPath-windows.exe` (portátil) |
| Linux (Debian/Ubuntu) | `spraypath_15.0_amd64.deb` — `sudo apt install ./spraypath_15.0_amd64.deb`; aparece no menu de aplicativos e no terminal como `spraypath` |
| Linux (outras distros) | `SprayPath-linux.tar.gz` (extraia e execute `./SprayPath`) |
| macOS | `SprayPath-macos.zip` (contém `SprayPath.app`) |

Cada plataforma acompanha um `SHA256SUMS-*.txt` para conferir a integridade do download.

Não é preciso instalar Python. O Windows pode mostrar o aviso "SmartScreen" para programas não assinados: clique em *Mais informações → Executar assim mesmo*.

### 2.2 A partir do código-fonte

```bash
pip install -r requirements.txt
python SprayCoating_15.py        # ou: python -m spraypath
```

Requer Python 3.9+ com Tkinter (no Linux: `sudo apt install python3-tk`).

---

## 3. Visão geral da interface

A janela tem **painel de parâmetros à esquerda** (rolável) e **quatro abas à direita**. Abaixo dos parâmetros ficam os botões principais:

* **Atualizar gráfico** — recalcula o plano e redesenha. Mensagens de aviso/erro aparecem na barra inferior.
* **Gerar G-code** — pede onde salvar e grava o arquivo `.gcode`.

### Configurações simples e avançadas
No topo do painel, a caixa **Mostrar configurações avançadas** controla o que aparece:

* **Simples (padrão):** perfil de máquina, altura do bico, largura do spray, substrato (forma e dimensões), área de deposição, padrão/direções, retorno centralizado, passo, camadas e velocidade.
* **Avançadas:** altura de segurança, centro do substrato, grade de amostras, deslocamento da área, ângulos extras, ondulação máxima, entrelaçamento, margens automáticas, compensação por PWM, aceleração, controle do spray, zonas proibidas, mesa e G-code.

Os valores ocultos **continuam valendo** (os padrões, ou o que veio de um arquivo carregado).

### Ajuda em cada parâmetro
Ao lado de cada parâmetro há um **?** discreto. Clicar nele abre a aba **Ajuda dos parâmetros** já posicionada na explicação daquele item (destacada em amarelo por alguns segundos).

### As quatro abas

| Aba | O que mostra |
|---|---|
| **Percurso e altura do bico** | A **mesa inteira** (com suas medidas) em X–Y, com substrato, área de deposição, zonas proibidas e o percurso. Para não poluir, só as **primeiras camadas** são desenhadas (padrão: 2; mude em *Camadas exibidas*). Abaixo, um perfil fino X–Z com a altura do bico, a altura de segurança, o substrato, grampos e o cone do spray. O botão **Animar percurso** mostra a evolução da deposição. |
| **Mapa de densidade** | Mapa de calor da dose simulada sobre a mesa inteira, com o CV do substrato. Fora da região percorrida a dose é zero. |
| **Corte do filme** | Topografia prevista do filme (dose relativa, ou espessura em µm se houver calibração) em dois cortes: ao longo de X e ao longo de Y. Escolha a posição dos cortes (em mm; `auto` = centro do substrato). *Ampliar eixo vertical* destaca a ondulação; desligado, mostra a escala completa desde zero. |
| **Ajuda dos parâmetros** | Explicação de todos os parâmetros, na ordem do painel. |

**Como ler o gráfico do percurso.** Linhas coloridas = direções de zigue-zague; linha tracejada vermelha = contorno do substrato; contorno preto = área de deposição; tracejado roxo = linha de teste/purga; laranja = deslocamento com spray ligado fora da área; cinza pontilhado = deslocamentos com spray desligado.

Menus:

| Menu | Itens |
|---|---|
| **Arquivo** | Salvar/Carregar parâmetros, Recentes, Gerar G-code, Analisar arquivo G-code, Sair |
| **Ferramentas** | Otimizar parâmetros, Animar percurso, Comparar com medição, Calibrar a pegada do spray |
| **Idioma** | English / Português (reinicia a janela) |
| **Ajuda** | Sobre o programa |

---|---|
| **Arquivo** | Salvar/Carregar parâmetros, Recentes, Gerar G-code, Analisar arquivo G-code, Sair |
| **Ferramentas** | Otimizar parâmetros, Animar percurso, Comparar com medição, Calibrar a pegada do spray |
| **Idioma** | English / Português (reinicia a janela) |
| **Ajuda** | Sobre o programa |

**Como ler o gráfico do percurso.** Linhas coloridas = direções de zigue-zague; linha tracejada vermelha/branca = contorno do substrato; tracejado roxo = linha de teste/purga; laranja = deslocamento com spray ligado fora da área; cinza pontilhado = deslocamentos com spray desligado. O gráfico da direita mostra a dose simulada e o CV no título.

---

## 4. Primeiro G-code em 6 passos

Use o exemplo `01_retangular_basico.json` como ponto de partida (ou os valores padrão, que são os mesmos).

1. **Máquina.** Em *Perfil de máquina* escolha o seu equipamento (ou deixe o padrão) e confira *Mesa* (tamanho 220 × 220 mm).
2. **Bico.** Informe *Altura do bico* (10 mm acima do substrato) e *Altura de segurança*.
3. **Spray.** Informe *Largura do spray (90% da massa)* — 5 mm no padrão. Se tiver medidas reais, use depois a calibração (8.2).
4. **Substrato.** Escolha a *Forma* e as dimensões. Deixe *Centro X/Y* em `auto` para centralizar na mesa.
5. **Percurso.** Escolha o padrão (zigue-zague), as direções (horizontal e vertical juntas dão boa homogeneidade), o *Passo*, as *Camadas* e a *Velocidade*.
6. Clique **Atualizar gráfico**, confira o CV e os avisos, e então **Gerar G-code**.

![Exemplo 1](img/01_retangular_basico.png)

Resultado desse exemplo: CV **0,05%**, tempo estimado **1,35 min**, 192 linhas de G-code.

---

## 5. Referência dos campos

> Campos marcados como *(avançado)* só aparecem com **Mostrar configurações avançadas**: altura de segurança, centro X/Y do substrato, grade de amostras, deslocamento do centro da área, ângulos extras, ondulação máx., entrelaçamento, margens automáticas, PWM, aceleração, controle do spray, zonas proibidas, mesa e G-code.

### Perfil de máquina
Predefinições de mesa, avanços e comandos de spray. Veja a seção 9.

### Bico
| Campo | Significado |
|---|---|
| Altura do bico | Z de trabalho do bico em relação ao topo do substrato (mm). A pegada depende dela. |
| Altura de segurança | Z usado nos deslocamentos entre regiões (mm). Deve ficar acima de grampos/obstáculos. |

### Pegada do spray
| Campo | Significado |
|---|---|
| Largura do spray (90% da massa) | Largura efetiva do jato (mm). Determina σ do modelo gaussiano (spray circular: σ = largura ÷ 4,29; 1,17 mm para 5 mm). Também pode ser obtida por calibração. |

### Substrato
| Campo | Significado |
|---|---|
| Forma | Retângulo, círculo, elipse ou polígono (contorno lido de DXF, SVG ou CSV). |
| Largura (x) / Diâmetro | Dimensão em X; para círculo, o diâmetro. |
| Comprimento (y) | Dimensão em Y (elipse e retângulo). |
| Espessura (z) | Espessura do substrato (mm), usada para ajustar o Z. |
| Centro X / Y | Posição do centro na mesa; `auto` centraliza. |

### Grade de amostras
Vários substratos idênticos sobre a mesa, pulverizados numa única execução. *Amostras em X/Y* define a quantidade; *Distância X/Y (centro a centro)* define o espaçamento. As amostras são percorridas em serpentina para reduzir deslocamentos (exemplo 6.10).

### Área de deposição (limite do zigue-zague)
Região onde o spray realmente age. Duas formas de defini-la:

* **Por offset** — a área é o substrato crescido (ou reduzido, se negativo) em *Offset X/Y (cada lado)*. Exemplo: offset 3 mm num substrato de 50 × 20 dá uma área 56 × 26.
* **Digitada** — você informa *Largura/Comprimento da área* e, se quiser, o *Deslocamento do centro X/Y*.

### Padrão de percurso
| Campo | Significado |
|---|---|
| Padrão | *Zigue-zague*, *Espiral* ou *Concêntrico* (os dois últimos seguem o contorno, bons para círculos e elipses). |
| Direções | Horizontal (—), Vertical (\|), Diagonal "/" (45°), Diagonal "\\" (135°). Marque uma ou combine as quatro. Cada camada usa uma direção, em rodízio. |
| Ângulos extras (°) | Lista de ângulos livres, por exemplo `0, 60, 120`. Quando preenchido, substitui as caixas de direção. |
| Retorno centralizado | Passada de volta entre duas linhas já feitas (6.6). |
| Entrelaçar camadas | Desloca cada camada em Δ/m e alterna a ordem, para que picos de uma camada caiam nos vales da outra. |
| Margens/sobrecurso automáticos | Recomendado ligado. |
| Compensar aceleração com a potência do spray (PWM) | Reduz a vazão (`M106 S…`) quando o bico desacelera, mantendo a dose constante em cantos e curvas. Útil em espirais e a baixa velocidade. |
| PWM mínimo | Menor valor de PWM (0–255) que o seu bico ainda atomiza bem. |

### Passo, camadas e velocidade
| Campo | Significado |
|---|---|
| Passo | Distância entre linhas (mm). |
| Ondulação máx. por camada | Limite (%) para o aviso de ondulação do passo escolhido. |
| Camadas (repetições) | Número de repetições do padrão. |
| Velocidade | Velocidade de deposição (mm/min). |
| Aceleração da impressora | Em mm/s²; usada para sobrecurso e simulação. |

### Controle do spray
| Campo | Significado |
|---|---|
| Spray LIGA/DESLIGA | Modo de acionamento: contínuo, ou ligado/desligado por linha. |
| Espera após ligar | Pausa (s) para o spray estabilizar antes de mover. |
| Incluir linha de teste / purga | Faz uma linha antes do substrato para desentupir/estabilizar o bico. |

### Zonas proibidas
Uma por linha. Formatos:

```
rect x0 y0 x1 y1
circle cx cy d
ellipse cx cy largura comprimento
```

Acrescente `h=altura` para informar a altura de um grampo (mm). O spray é desligado ao passar sobre a zona; se o bico (altura de trabalho) bater no grampo, o preflight avisa (exemplo 6.12).

### Mesa e Máquina / G-code
*Largura/Comprimento* e *Temperatura* da mesa (0 = não aquecer); *Velocidade em Z*; *Offset do bico X/Y* (se o bico de spray é deslocado do eixo da cabeça, o programa compensa o percurso); comandos de G-code personalizados de início, fim, spray ligado/desligado.

---

## 6. Exemplos práticos

Cada exemplo mostra: objetivo, o que mudar em relação ao padrão, resultado e dica. Todos usam bico a 10 mm, spray de 5 mm, passo 2,25 mm, 4 camadas e 5000 mm/min, **exceto onde indicado**. Carregue o arquivo `.json` correspondente para reproduzir.

### 6.1 Retângulo básico — `01_retangular_basico.json`
**Objetivo:** cobrir um substrato 50 × 20 mm com a área de deposição igual ao substrato.
**Parâmetros:** padrão do programa (horizontal + vertical).
**Resultado:** CV 0,05% · 1,35 min · 192 linhas.

![01](img/01_retangular_basico.png)

**Dica:** com área igual ao substrato, a borda recebe a dose completa porque as margens automáticas fazem o bico ir 3σ além do contorno.

### 6.2 Área maior que o substrato (offset) — `02_area_por_offset.json`
**Objetivo:** garantir cobertura até a borda mesmo com pequenos desalinhamentos.
**Parâmetros:** *Definida por* = offset; *Offset X* = 3, *Offset Y* = 3.
**Resultado:** área 56 × 26 mm · CV 0,05% · 1,66 min.

![02](img/02_area_por_offset.png)

**Dica:** offset negativo *reduz* a área — útil para deixar uma moldura sem revestimento.

### 6.3 Área digitada e deslocada — `03_area_digitada.json`
**Objetivo:** depositar numa região específica, não centrada no substrato.
**Parâmetros:** *Definida por* = digitada; *Largura da área* 60, *Comprimento* 30, *Deslocamento do centro X* = 5.
**Resultado:** área 60 × 30 mm · CV 0,05% · 1,88 min.

![03](img/03_area_digitada.png)

### 6.4 Somente diagonais — `04_diagonais.json`
**Objetivo:** evitar que o padrão siga os eixos do substrato (por exemplo, para reduzir listras visíveis).
**Parâmetros:** desmarcar *Horizontal* e *Vertical*; marcar *Diagonal /* e *Diagonal \\*.
**Resultado:** CV < 0,01% · 1,68 min · 252 linhas.

![04](img/04_diagonais.png)

### 6.5 Ângulos livres — `05_angulos_livres.json`
**Objetivo:** distribuir as camadas em 0°, 60° e 120° (a cada 60°, direções uniformemente espaçadas).
**Parâmetros:** *Ângulos extras* = `0, 60, 120`; *Camadas* = 3.
**Resultado:** CV 0,39% · 1,17 min.

![05](img/05_angulos_livres.png)

### 6.6 Retorno centralizado — `06_retorno_centralizado.json`
**Objetivo:** passada de volta no centro entre duas linhas já feitas (ex.: linhas a 5 mm; retorno em 2,5 mm).
**Parâmetros:** somente *Vertical*; *Passo* = 2,5; *Camadas* = 2; marcar *Retorno centralizado*.
**Como funciona:** a ida percorre as linhas alternadas (0, 5, 10, …) e a volta preenche as intermediárias (2,5, 7,5, …). O passo final entre linhas vizinhas continua sendo o *Passo* — por isso, para "5 mm → 2,5 mm", informe **Passo = 2,5**.
**Resultado:** CV 0,03% · 0,66 min · 82 linhas.

![ordem](img/ordem_retorno_centralizado.png)
![06](img/06_retorno_centralizado.png)

**Dica:** entre duas passadas vizinhas passa-se um intervalo maior que no modo normal, o que ajuda quando o material seca/assenta e as linhas já feitas já tiveram tempo de espalhar.

### 6.7 Substrato circular — `07_circular.json`
**Objetivo:** revestir um disco de Ø 30 mm com zigue-zague limitado pelo contorno.
**Parâmetros:** *Forma* = círculo; *Diâmetro* = 30; *Offset X* = 2; as quatro direções.
**Resultado:** área Ø 34 mm · CV 0,34% · 1,31 min.

![07](img/07_circular.png)

**Dica:** as linhas terminam exatamente no limite (substrato + offset); o spray é ligado e desligado em cada corda.

### 6.8 Substrato elíptico — `08_elipse.json`
**Parâmetros:** *Forma* = elipse; 50 × 25 mm; offset 2 mm; quatro direções.
**Resultado:** área 54 × 29 mm · CV 0,34% · 1,58 min.

![08](img/08_elipse.png)

### 6.9 Espiral num disco — `09_espiral_circulo.json`
**Objetivo:** percurso contínuo, sem liga/desliga, em substrato circular.
**Parâmetros:** *Forma* = círculo Ø 40; *Padrão* = espiral; *Velocidade* = 1500; *Camadas* = 2; ligar *Compensar aceleração (PWM)*.
**Resultado:** CV 2,34% · 1,49 min · 2882 linhas de G-code.

![09](img/09_espiral_circulo.png)

**Dicas:**
* O centro da espiral recebe um pouco mais de material (ponto amarelado no mapa), pois o bico desacelera ali. A compensação por PWM atenua esse efeito.
* A espiral gera muitos segmentos curtos (≈ 2900 linhas); use uma velocidade menor (≤ 2000 mm/min) para o firmware acompanhar.
* Camadas alternam entre espiral para dentro e para fora.

### 6.10 Polígono (hexágono) — `10_poligono_hexagono.json`
**Objetivo:** substrato de forma qualquer.
**Parâmetros:** *Forma* = polígono; carregue o contorno (aqui [`hexagono.csv`](../examples/hexagono.csv), com pares `x,y` por linha); *Offset X* = 2.
**Resultado:** CV 0,05% · 2,08 min.

![10](img/10_poligono_hexagono.png)

**Dica:** o contorno pode vir de DXF ou SVG. Contornos côncavos são substituídos pela envoltória convexa; para excluir reentrâncias, use zonas proibidas.

### 6.11 Grade 2 × 2 de amostras — `11_grade_2x2.json`
**Objetivo:** produzir quatro amostras iguais numa só rodada.
**Parâmetros:** *Amostras em X* = 2, *em Y* = 2; *Distância X* = 80, *Y* = 50; *Camadas* = 2.
**Resultado:** CV 0,48% (pior amostra) · 2,61 min · 376 linhas.

![11](img/11_grade_2x2.png)

**Dica:** o CV exibido é o da **pior** amostra. Use *Amostra nº* na comparação (8.3) para analisar cada uma.

### 6.12 Zona proibida (grampo) — `12_zona_proibida.json`
**Objetivo:** não pulverizar sobre um grampo ao lado do substrato.
**Parâmetros:** em *Zonas proibidas*: `rect 138 100 150 120 h=3`.
**Resultado:** CV 0,05% · 1,35 min · 280 linhas (as linhas extras são os pontos onde o spray desliga/liga).

![12](img/12_zona_proibida.png)

**Dica:** com bico a 10 mm e grampo de 3 mm não há colisão. Se o grampo tivesse 10 mm ou mais (≥ altura do bico − 0,5 mm) e estivesse no caminho, o preflight acusaria colisão (seção 7).

---

## 7. Verificações automáticas (preflight)

Antes de gerar o G-code o programa confere o plano. **Erros** impedem a geração; **avisos** só informam.

| Mensagem (resumo) | Tipo | Causa provável | O que fazer |
|---|---|---|---|
| Movimentos saem do curso da máquina (0–X × 0–Y mm) | Erro | Substrato + margens/sobrecurso excedem a mesa | Reduza offsets ou amostras, mude o centro ou ajuste o tamanho da mesa. |
| Altura do bico não está acima do topo do substrato | Erro | Altura do bico ≤ espessura | Aumente a altura do bico. |
| Obstáculo N (altura h) é cruzado por movimentos: colisão | Erro | Grampo com `h` ≥ altura do bico − 0,5 mm no caminho | Aumente a altura do bico, reduza `h=` ou afaste a zona. |
| Pouca folga entre bico e topo do substrato / altura de segurança abaixo do substrato | Aviso | Alturas muito próximas | Aumente a altura do bico ou a de segurança. |
| Zonas proibidas exigem controle automático do spray (M106/M107) | Aviso | Spray em modo manual | Use controle automático. |
| Amostras N e M mais próximas que a margem do spray | Aviso | Grade apertada demais | Aumente a distância entre amostras. |
| A área de deposição é menor que o substrato | Aviso | Offset negativo ou área digitada pequena | Confirme se é intencional: as bordas ficam com menos material. |
| Não uniformidade prevista alta (CV > 5%) | Aviso | Passo grande, poucas camadas | Reduza o passo, aumente as camadas, ative o entrelaçamento ou use *Otimizar*. |
| Espiral/concêntrico: a essa velocidade e aceleração o bico não consegue... | Aviso | Velocidade alta para curvas | Reduza a velocidade ou ligue o PWM. |
| O G-code tem muitas linhas; alguns firmwares têm dificuldade | Aviso | Espirais muito longas | Reduza a velocidade/área ou divida a tarefa. |
| Zona proibida N sobrepõe a área de deposição | Info | — | Essa parte fica sem revestimento. |

---|---|---|
| Percurso fora da mesa | Substrato + margens excedem a mesa | Diminua offsets/amostras, mude o centro ou aumente a mesa no perfil. |
| Bico colide com a zona proibida | Altura do grampo ≥ altura do bico | Aumente a altura do bico ou reduza `h=`. |
| Não uniformidade alta (CV > 5%) | Passo grande demais, velocidade muito alta, poucas camadas | Reduza o passo, aumente as camadas, entrelace as camadas ou use *Otimizar*. |
| Área menor que o substrato | Offset negativo ou área digitada pequena | Confirme se é intencional. |
| Ondulação por camada acima do limite | Passo grande em relação à largura do spray | Use passo ≈ largura ÷ 2,2. |
| Velocidade acima do limite da máquina | Velocidade/aceleração incompatíveis | Reduza a velocidade ou escolha outro perfil. |

---

## 8. Ferramentas

### 8.1 Otimizar parâmetros
*Ferramentas → Otimizar parâmetros...* testa combinações de passo, camadas, velocidade e retorno centralizado e lista as melhores por CV e tempo.

1. Em **Objetivo**, escolha *Nenhum* (só uniformidade), *Dose-alvo* ou *Espessura-alvo (µm)*; informe o valor.
2. Defina limites: *Tempo máx.*, velocidade mín./máx., camadas máx.
3. **Executar**. Selecione uma linha da tabela e clique **Aplicar selecionado** — os campos principais são preenchidos automaticamente.

### 8.2 Calibrar a pegada do spray
Use quando você já mediu o perfil de uma linha real (por exemplo, perfilometria ou escaneamento).

1. Pulverize **uma linha de teste** sobre o substrato, em velocidade conhecida.
2. Meça o perfil perpendicular à linha e salve num CSV com duas colunas `posição_mm, valor`. Exemplo: [`perfil_linha_teste.csv`](../examples/perfil_linha_teste.csv) (dados sintéticos de uma linha a 3000 mm/min).
3. *Ferramentas → Calibrar a pegada do spray...*: **Procurar...** o arquivo, informe *Velocidade da linha de teste* (3000) e clique **Ajustar**.
4. O gráfico mostra a curva medida e o ajuste gaussiano. Para o exemplo, σ ≈ 1,6 mm. Clique **Usar esta pegada**; a janela principal passa a usar σ e vazão calibrados (indicados no painel). **Remover calibração** volta ao modelo padrão.

### 8.3 Comparar com medição
Compara o mapa simulado com um mapa real (deposição medida).

1. Calcule o plano (**Atualizar gráfico**).
2. *Ferramentas → Comparar com medição...* → **Procurar...** o arquivo: matriz CSV/NPY, imagem PNG/TIF ou colunas `x,y,valor`. Exemplo: [`mapa_medido.csv`](../examples/mapa_medido.csv).
3. Para matrizes e imagens, informe a extensão física em mm: **x0, y0, x1, y1** = `80, 95, 140, 125` no exemplo (com o plano do exemplo 6.1).
4. Se a imagem for escura onde há mais material, marque **Inverter valores**. Em grades de amostras, escolha **Amostra nº**.
5. **Comparar**: aparecem simulado, medido e a diferença (±30%). Ambos são normalizados pela média dentro da área.

O mapa de exemplo mostra um gradiente suave (≈ ±10% ao longo de X), típico de inclinação do substrato ou da mesa.

### 8.4 Animar percurso
*Ferramentas → Animar percurso...* reproduz o movimento do bico com spray ligado/desligado e a dose acumulando. Útil para apresentar o processo ou localizar movimentos inesperados.

### 8.5 Analisar arquivo G-code
*Arquivo → Analisar arquivo G-code...* abre um `.gcode` existente (do programa ou de outra fonte) e simula a deposição dele, incluindo `M106 S…` e offset do bico, para comparar estratégias de percurso.

---

## 9. Perfis, parâmetros salvos e idioma

* **Perfil de máquina:** guarda tamanho de mesa, avanços e comandos de spray de cada equipamento. Escolha-o na primeira seção; ajustes manuais viram um perfil "personalizado".
* **Salvar / Carregar parâmetros:** grava todos os campos num `.json` (veja `examples/`). Arquivos de versões anteriores (13/14) são convertidos automaticamente. *Recentes* lista os últimos usados.
* **Persistência:** a janela reabre com a última configuração.
* **Idioma:** *Idioma → Português / English*; a janela reinicia com o novo idioma.

---

## 10. Boas práticas e perguntas frequentes

**Qual padrão devo usar?** Retângulo: horizontal + vertical, 4 camadas. Círculo/elipse: quatro direções ou espiral. Peças delicadas ou de forma irregular: polígono com offset pequeno.

**O CV simulado é 0,05%, mas meu filme real é irregular.** O modelo supõe vazão constante e superfície plana. Calibre a pegada (8.2), confira o nivelamento e compare com uma medição (8.3).

**Quantas camadas usar?** Duas a quatro com velocidade alta e passo pequeno costumam ser melhores que uma única camada lenta. Use *Otimizar* para quantificar.

**Qual a velocidade máxima?** Depende da aceleração e do tamanho dos segmentos. Em percursos com muitos segmentos curtos (espiral), fique abaixo de ~2000 mm/min e ligue o PWM.

**As bordas ficam mais finas.** Confirme que *Margens/sobrecurso automáticos* está ligado e use um offset ≥ 0.

**O bico entope no início.** Ligue *Incluir linha de teste/purga* e aumente *Espera após ligar*.

**O G-code abre mas a máquina para.** Confira os comandos personalizados de início/fim/spray do perfil e o comando de PWM (`M106`/`M107`) do seu firmware.

**Posso usar o G-code em robô?** O arquivo é G-code padrão (G0/G1/M106/M107). Adapte os comandos em *Máquina / G-code*.

**A janela não abre no Linux.** Instale `python3-tk`; sem tela use `xvfb-run -a python SprayCoating_15.py`.

---

## 11. Glossário

| Termo | Significado |
|---|---|
| Dose | Quantidade de material depositada por unidade de área (unidades do modelo ou µm, se calibrado). |
| CV | Coeficiente de variação da dose na área de deposição. |
| Passo (Δ) | Distância entre linhas paralelas. |
| σ | Desvio-padrão da gaussiana do spray (= largura ÷ 4,29 no modelo padrão). |
| Sobrecurso | Trecho percorrido além da área para acelerar/desacelerar fora dela. |
| Entrelaçar | Deslocar camadas sucessivas em Δ/m para que picos e vales se compensem. |
| PWM | Modulação da potência do spray (`M106 S0–255`). |
| Preflight | Verificações automáticas antes de gerar o G-code. |
| Zona proibida | Região sobre a qual o spray é desligado (e a altura é checada). |
| Perfil de máquina | Conjunto de parâmetros de um equipamento. |

---

## 12. Linha de comando e desenvolvimento

```bash
python -m spraypath                         # abre a interface
python -m unittest discover -s tests        # testes (xvfb-run -a no Linux sem tela)
python build_exe.py --test                  # gera dist/SprayPath e testa o executável
python tools/make_manual_assets.py          # regenera examples/ e docs/img/
python tools/compare_gcode.py antigo.gcode novo.gcode --model spray_model.json --height 20 \
       --roi X0 Y0 X1 Y1 --png cmp.png
```

O fluxo de CI (`.github/workflows/build.yml`) roda os testes, constrói os executáveis para Windows/Linux/macOS, executa `--selftest` no binário e publica os artefatos em tags.
