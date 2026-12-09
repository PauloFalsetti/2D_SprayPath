# 2D_SprayPath

Link para baixar o executável:

https://drive.google.com/file/d/1daao_0ycE_MjBK9q8qfaUmfciIoflVZ6/view?usp=sharing

## Documentação

- 📖 **[Manual do usuário](docs/MANUAL.md)** — passo a passo, referência dos campos, 12 exemplos práticos com figuras, calibração e comparação com medições, perguntas frequentes.
- 📁 **[examples/](examples)** — parâmetros prontos (`.json`) para carregar em *Arquivo → Carregar parâmetros...*, mais dados de exemplo (`hexagono.csv`, `perfil_linha_teste.csv`, `mapa_medido.csv`). Regenerados por `python tools/make_manual_assets.py`.

## Interface em abas

- **Percurso e altura do bico**: mesa inteira, só as primeiras camadas (configurável) e perfil X–Z do bico; animação.
- **Mapa de densidade**: mapa de calor da dose na mesa inteira.
- **Corte do filme**: topografia prevista do filme em cortes ao longo de X e Y.
- **Ajuda dos parâmetros**: cada campo tem um **?** que leva direto à sua explicação.
- Configurações **simples** por padrão; **avançadas** com a caixa *Mostrar configurações avançadas*.

## Instaladores

| Sistema | Arquivo | Como instalar |
|---|---|---|
| Windows | `SprayPath-Setup-windows.exe` | Execute o instalador (não precisa de administrador; atalho opcional na área de trabalho). |
| Debian/Ubuntu | `spraypath_<versão>_amd64.deb` | `sudo apt install ./spraypath_<versão>_amd64.deb` |

Gerados automaticamente pelo GitHub Actions (aba *Actions* → artefatos, ou *Releases* nas tags). Localmente: `python build_exe.py` e depois `python tools/build_deb.py` (Linux) ou `iscc installer\SprayPath.iss` (Windows, com Inno Setup).

## Versão 15

`SprayCoating_15.py` (ou `python -m spraypath`) abre a nova interface. Pronto para gerar executável (veja abaixo).

### Padrões, formas e áreas
- **Área de deposição ajustável**: por *offset* em X e Y a partir da borda do substrato (negativo encolhe) **ou** por dimensões digitadas, com deslocamento opcional do centro. O substrato pode ficar em qualquer ponto da mesa (Centro X/Y).
- **Direção das linhas**: horizontal, vertical, diagonal `/`, diagonal `\`, **qualquer ângulo** (campo *Extra angles*, ex.: `30, 60, 120`), isoladas ou combinadas. As camadas percorrem as direções em sequência.
- **Retorno centralizado**: a ida usa linhas a 2×Step e a volta passa no centro de cada par já percorrido (passo final = Step; para o exemplo 5 mm → 2,5 mm use Step = 2,5).
- **Espiral e contornos concêntricos** (melhores para círculos/elipses; em curvas fechadas o bico não mantém a velocidade, então use velocidade baixa ou a compensação de vazão).
- **Substratos retangulares, circulares, elípticos e poligonais** (contorno de arquivo **DXF, SVG ou CSV**; contornos côncavos viram a envoltória convexa). O zigue-zague é limitado pelo contorno + offset.
- **Grade de amostras** (N×M) pulverizadas numa só execução, em ordem serpentina.
- **Zonas proibidas** (grampos, sensores): o spray é desligado dentro delas; com `h=` o obstáculo entra na verificação de colisão.

### Qualidade da deposição
- **Otimização automática** (*Tools → Optimize*): varre passo, camadas, retorno centralizado e velocidade, simula cada combinação e ordena por homogeneidade. Aceita alvo de dose (ou de espessura, com modelo calibrado) e tempo máximo.
- **Compensação de aceleração**: onde o bico ainda acelera/freia/curva sobre a área útil, a vazão é reduzida proporcionalmente à velocidade (`M106 S<pwm>`). O simulador usa um planejador de velocidade tipo firmware (aceleração, desvio de junção, look-ahead), então a previsão e a compensação concordam.
- **Calibração da pegada** (*Tools → Calibrate*): ajusta uma gaussiana ao perfil transversal medido de uma linha de teste (σ e vazão).
- **Comparação com medição** (*Tools → Compare*): mapa medido (matriz CSV/NPY, imagem ou x,y,valor) × simulado, com RMSE, correlação e mapa de diferença.
- **Animação** do percurso com a dose acumulando.

### Segurança
- **Verificação pré-voo** ao gerar o G-code: curso da máquina (com offset do bico), folga bico–substrato, colisão com grampos, amostras muito próximas, qualidade prevista. Erros bloqueiam; avisos pedem confirmação.
- **Perfis de máquina** (mesa, aceleração, comandos de spray/PWM, offset do bico, G-code inicial/final, mesa sem aquecimento) salvos na pasta de configuração do usuário.

### Uso
- Cálculo em segundo plano (a janela não congela), última sessão restaurada ao abrir, lista de parâmetros recentes.
- Interface em **inglês e português** (menu *Language*).
- `SprayPath --selftest` abre a interface, calcula vários casos e fecha (código de saída 0 = ok).

### Gerar o executável

```
pip install -r requirements-build.txt
python build_exe.py --test   # dist/SprayPath(.exe|.app) e teste do executável gerado
```

Não exige Python nem bibliotecas no computador de destino. O PyInstaller gera para o sistema em que roda. O workflow `.github/workflows/build.yml` (Actions → *Build executables*; ou ao criar uma tag `v*`) roda os testes, gera os três sistemas, **testa cada executável com `--selftest`**, cria o instalador do Windows (`installer/SprayPath.iss`, Inno Setup), grava checksums SHA-256 e, em tags, publica tudo na página de *Releases*.

Assinatura (evita alertas do SmartScreen/Gatekeeper) é opcional e exige certificado próprio: cadastre os segredos `WINDOWS_CERT_BASE64` e `WINDOWS_CERT_PASSWORD` (Windows) ou `MACOS_CERT_BASE64`, `MACOS_CERT_PASSWORD` e `MACOS_SIGN_IDENTITY` (macOS). Sem eles, os passos de assinatura são ignorados.

### Estrutura

| módulo | função |
|---|---|
| `geometry.py` | regiões (retângulo, elipse, polígono convexo): cordas, deslocamento do contorno, pertinência |
| `planner.py` | zigue-zague (ângulos livres, retorno centralizado), espiral/concêntrico, grade, zonas proibidas |
| `speedplan.py` | planejador de velocidade (aceleração, desvio de junção, look-ahead) |
| `gcode.py` | G-code, perfil de máquina, offset do bico, compensação de vazão (PWM) |
| `simulate.py` | G-code → dose (lê M106 S, offsets); métricas |
| `session.py`, `preflight.py` | configurações, cálculo completo e verificações |
| `optimize.py`, `calibration.py`, `compare.py`, `animation.py`, `shapes_io.py` | ferramentas |
| `gui.py`, `dialogs.py`, `ui_common.py` | interface |
| `config.py`, `i18n.py`, `i18n_pt.py` | configuração do usuário e idiomas |

Testes: `python3 -m unittest discover -s tests` (os da interface precisam de display; no Linux sem tela use `xvfb-run -a`).

## Versão 14 — raster homogêneo

`SprayCoating_14.py` usa o pacote `spraypath/` (núcleo sem interface):

| módulo | função |
|---|---|
| `footprint.py` | pegada do spray: gaussiana pela largura (2·r90) **ou** `spray_model.json` do SprayCoater Precision, reescalado para a altura do bico |
| `planner.py` | raster: passo ligado à pegada, margens/sobrecurso automáticos, entrelaçamento de camadas, ordem alternada, deslocamentos contornando o alvo (v14; ampliado na v15) |
| `gcode.py` | G-code com as mesmas convenções da v13 (G92, M140/M190, Z relativo) e controle de spray M106/M107 |
| `simulate.py` | lê qualquer G-code e simula a dose (aceleração trapezoidal + convolução com a pegada); métricas de homogeneidade |

O campo **Uniform area** agora é a área que deve ficar homogênea (normalmente o substrato); as margens são acrescentadas automaticamente.
Ao gerar o G-code, é salvo também `<nome>_plan.json` com o plano e a dose prevista, para comparar com a medição.

Comparar G-codes: `python3 tools/compare_gcode.py antigo.gcode novo.gcode --model spray_model.json --height 20 --roi X0 Y0 X1 Y1 --manual antigo.gcode --png cmp.png`

Testes: `python3 -m unittest discover -s tests`

![comparação](docs/comparacao_v13_v14.png)
