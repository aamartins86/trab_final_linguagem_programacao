# Inteligência Energética Brasileira

Pipeline ETL acadêmico para transformar dados públicos da Agência Nacional de Energia Elétrica (ANEEL) em informações reproduzíveis sobre a matriz elétrica brasileira.

> UNIFOR — Pós-graduação em Engenharia de Dados
>
> Disciplina: Linguagem de Programação para Engenharia de Dados
>
> Professor: Ms. Alex Lima

## 1. Introdução

O projeto aplica orientação a objetos, modularização, tratamento de exceções, decorators, empacotamento e logs a um problema real de engenharia de dados. A entrega mínima usa duas fontes da ANEEL: o SIGA, sobre geração centralizada, e a MMGD, sobre mini e microgeração distribuída.

Tecnologias: Python 3.11+, pandas, requests e pytest. Não são necessários banco de dados, Docker ou serviços em nuvem para executar a solução.

```mermaid
flowchart LR
    A[SIGA / ANEEL] --> E[Extrair]
    B[MMGD / ANEEL] --> E
    E --> I[data/input]
    I --> T[Transformar]
    T --> S[data/stage]
    S --> C[Carregar]
    C --> R[resultado: dimensões e fatos]
    E -. métricas .-> L[logs/execucao.log]
    T -. métricas .-> L
    C -. métricas .-> L
```

## 2. Sobre os dados

- **Capacidade instalada** mede a potência nominal disponível, expressa aqui em kW ou MW. Ela não equivale à energia efetivamente produzida.
- **Potência outorgada** é a potência autorizada pela ANEEL; a potência fiscalizada representa o valor acompanhado pela fiscalização.
- **Geração efetiva** seria energia produzida ao longo de um período (MWh ou TWh). Este P0 não usa dados do ONS e não calcula esse indicador.
- **Geração distribuída (MMGD)** reúne pequenos sistemas conectados às redes de distribuição, como painéis fotovoltaicos em residências e empresas.
- **Unidades beneficiadas** são unidades consumidoras que recebem créditos da energia excedente de um empreendimento MMGD.
- Uma fonte é classificada como renovável quando sua descrição indica energia solar, eólica, hídrica, biomassa, biogás, marés ou resíduos.

SIGA e MMGD possuem granularidades distintas e não são somados. O SIGA tem uma linha por empreendimento/CEG no snapshot; a MMGD tem uma linha por empreendimento conectado. Isso evita dupla contagem e junções muitos-para-muitos.

## 3. Fontes de dados

| Fonte | Conteúdo e cobertura | Formato usado | Atualização informada | Licença |
|---|---|---|---|---|
| [SIGA — ANEEL](https://dadosabertos.aneel.gov.br/dataset/siga-sistema-de-informacoes-de-geracao-da-aneel) | Parque gerador nacional em diferentes fases | CSV, snapshot mensal | Mensal e diária; recurso consultado em 10/12/2026 | ODbL |
| [MMGD — ANEEL](https://dadosabertos.aneel.gov.br/dataset/relacao-de-empreendimentos-de-geracao-distribuida) | Conexões de mini e microgeração desde dezembro de 2008 | CSV compactado em ZIP | Diária; página atualizada em 09/12/2026 | ODbL |

Os endereços dos recursos estão centralizados em `config/fontes.json`. Cada execução registra URL, nome, tamanho e contagem no manifesto local `data/input/manifesto_extracao.json`. Os dados brutos, intermediários e resultados são recriados pelo pipeline e não são versionados.

Limitações conhecidas: as fontes são snapshots sujeitos a revisões; capacidade não representa energia produzida; a ANEEL informou interrupção temporária da atualização MMGD entre 23/09/2025 e 13/11/2025 durante migração de sistema; classificações renováveis dependem da descrição publicada.

## 4. Estrutura do projeto

```text
trabalho_final/
├── config/fontes.json             # catálogo e URLs oficiais
├── data/
│   ├── input/                     # arquivos brutos (gerados e ignorados)
│   └── stage/                     # dados padronizados (gerados e ignorados)
├── kpi_visao_executiva.svg        # painel gráfico versionado
├── logs/                          # log de execução (gerado e ignorado)
├── resultado/                     # somente dimensões e fatos (gerados e ignorados)
├── src/
│   ├── main.py                    # entrada executável
│   ├── task.py                    # classe abstrata Task
│   ├── pipeline.py                # orquestração e fail-fast
│   ├── tasks/                     # Extrair, Transformar e Carregar
│   └── utils/                     # logger, decorator e validadores
├── tests/                         # testes unitários sem acesso à rede
├── pyproject.toml                 # pacote instalável
├── requirements.txt               # dependências fixadas
└── README.md
```

A pasta local `necessidade_trabalho/` contém o enunciado e os rascunhos acadêmicos, está no `.gitignore` e jamais deve ser publicada.

## 5. Como implantar

Pré-requisitos: Git e Python 3.11 ou superior. VS Code é opcional.

```bash
git clone https://github.com/aamartins86/trab_final_linguagem_programacao.git trabalho_final
cd trabalho_final
python -m venv .venv
```

Ative o ambiente no Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

No Linux ou macOS:

```bash
source .venv/bin/activate
```

Instale e execute:

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python src/main.py
```

O download MMGD supera 100 MiB e pode levar alguns minutos. Não interrompa a primeira execução. Arquivos existentes e válidos em `data/input` são reutilizados; para uma extração inteiramente nova, apague manualmente apenas os arquivos dessa pasta e execute novamente.

Para instalar o pacote em modo editável, validar a importação e executar os testes:

```bash
python -m pip install -e .
python -c "from src.pipeline import Pipeline; print(Pipeline)"
pytest
```

Ao terminar, consulte os CSVs em `resultado/` e o histórico em `logs/execucao.log`. Se ocorrer timeout, confirme a internet e execute novamente; as tentativas para erros transitórios são automáticas. Se a ANEEL alterar colunas, o pipeline falhará com o nome do campo esperado em vez de publicar uma carga parcial.

## 6. Etapas do projeto

### 6.1 Extrair

```mermaid
flowchart LR
    S[SIGA CSV] --> D[requests + streaming]
    M[MMGD ZIP] --> D
    D --> V{arquivo válido?}
    V -->|sim| I[data/input + manifesto]
    V -->|não| X[erro e interrupção]
```

`Extrair` usa timeout, três tentativas limitadas para falhas transitórias, download em blocos e arquivo temporário `.part`. O ZIP MMGD é validado e seu maior CSV é extraído com proteção contra arquivo ausente. A contagem exclui cabeçalhos e a etapa exige pelo menos 10.000 registros reais somando as fontes.

### 6.2 Transformar

```mermaid
flowchart LR
    I[data/input] --> N[padronizar nomes e tipos]
    N --> D[remover duplicados]
    D --> P[excluir CPF/CNPJ e titular]
    P --> U[kW para MW]
    U --> S[data/stage]
```

SIGA é deduplicado por CEG. MMGD é processado em blocos de 100 mil linhas e deduplicado por código do empreendimento. Datas são convertidas para ISO `AAAA-MM-DD`; números com vírgula decimal são normalizados; potência em kW é também disponibilizada em MW. Nulos permanecem nulos quando zero alteraria o significado. Registros sem chave são rejeitados e todas as contagens vão para `qualidade_transformacao.json`.

Exemplo da regra de transformação:

| Antes | Depois |
|---|---|
| `MdaPotenciaInstaladaKW = "25,5"` | `potencia_instalada_kw = 25.5`; `potencia_instalada_mw = 0.0255` |
| `DthAtualizaCadastralEmpreend = "01/02/2026"` | `data_conexao = "2026-02-01"` |
| CPF/CNPJ e nome do titular | não são levados ao stage |

### 6.3 Carregar

```mermaid
flowchart LR
    S[data/stage] --> C[agregações validadas]
    C --> D[dimensões]
    C --> F[fatos]
    C --> A[análises e KPIs]
    D --> R[resultado/*.csv]
    F --> R
    A --> R
```

Todos os arquivos são UTF-8 e não possuem índice artificial do pandas. A carga é preparada em diretório temporário e só então publicada. A pasta `resultado/` contém exclusivamente tabelas de dados:

| Tabela | Grão |
|---|---|
| `dim_calendario.csv` | um dia |
| `dim_localidade.csv` | uma combinação UF–município |
| `dim_fonte_energetica.csv` | uma fonte energética |
| `dim_empreendimento.csv` | um empreendimento SIGA |
| `fct_capacidade_instalada.csv` | um empreendimento por snapshot SIGA |
| `fct_geracao_distribuida.csv` | UF, município, fonte e ano de conexão |

KPIs e análises não são misturados às tabelas. O painel executivo é gerado como `kpi_visao_executiva.svg`, enquanto a interpretação de negócio fica concentrada na seção seguinte.

## 7. Análise sobre os dados (insights)

Na execução validada em **10/12/2026**, o SIGA tinha referência de **01/12/2026** e a MMGD de **10/12/2026**. O pipeline transformou 4.876.084 registros oficiais em uma visão executiva do parque gerador brasileiro.

![Painel executivo com os principais KPIs do setor elétrico](kpi_visao_executiva.svg)

> **O retrato em uma frase:** o Brasil combina uma base elétrica predominantemente renovável com uma expansão contratada relevante e uma geração distribuída que já alcança milhões de consumidores.

### 7.1 Uma matriz grande — e majoritariamente renovável

A capacidade fiscalizada das usinas em operação chega a **221,3 GW**. Desse total, **84,85%** foi classificado como renovável. O resultado é sustentado principalmente pela força hídrica, mas eólica e solar já formam um segundo bloco expressivo de capacidade.

```mermaid
xychart-beta
    title "As cinco maiores fontes por capacidade fiscalizada"
    x-axis [Hidráulica, Eólica, Solar, Gás, Bagaço]
    y-axis "MW" 0 --> 120000
    bar [110243.944, 35690.051, 23893.767, 19766.605, 12513.437]
```

| Fonte | Capacidade fiscalizada | Leitura executiva |
|---|---:|---|
| Potencial hidráulico | 110.243,944 MW | permanece como a espinha dorsal da capacidade nacional |
| Cinética do vento | 35.690,051 MW | consolida a diversificação renovável em escala |
| Radiação solar | 23.893,767 MW | mostra relevância mesmo sem incluir a MMGD no total |
| Gás natural | 19.766,605 MW | oferece capacidade térmica complementar |
| Bagaço de cana | 12.513,437 MW | conecta geração elétrica e cadeia agroindustrial |

### 7.2 A próxima onda de capacidade já aparece no cadastro

Existem **90,6 GW** de potência outorgada em expansão: 8,9 GW em construção e 81,6 GW com construção ainda não iniciada. O volume equivale a aproximadamente **41%** da capacidade hoje fiscalizada em operação — um sinal do tamanho do pipeline, mas não uma garantia de entrada integral em serviço.

```mermaid
pie showData
    title "Capacidade outorgada em expansão"
    "Em construção" : 8918.505
    "Construção não iniciada" : 81647.836
```

**Oportunidade analítica:** acompanhar a migração entre fases permite identificar ritmo de execução, concentração territorial e tecnologias com maior conversão de outorga em operação.

### 7.3 A capacidade está distribuída de forma desigual pelo território

Cinco estados concentram parte relevante da potência fiscalizada. Minas Gerais e São Paulo aparecem praticamente empatados, enquanto Pará e Bahia reforçam a diversidade regional do parque gerador.

```mermaid
xychart-beta
    title "Estados líderes em capacidade fiscalizada"
    x-axis [MG, SP, PA, BA, PR]
    y-axis "MW" 0 --> 27000
    bar [25268.040, 25198.307, 23470.439, 22195.407, 17712.187]
```

Essa distribuição abre perguntas de negócio sobre infraestrutura de transmissão, proximidade da carga, disponibilidade de recursos naturais e riscos de concentração regional.

### 7.4 Geração distribuída já é um mercado de escala nacional

A MMGD soma **56,1 GW**, distribuídos por **4,85 milhões de empreendimentos**, e alcança **10,08 milhões de unidades consumidoras beneficiadas**. Em capacidade, o segmento já equivale a cerca de um quarto da potência fiscalizada das usinas centralizadas em operação.

```mermaid
flowchart LR
    A[4,85 milhões<br/>de empreendimentos] --> B[56,1 GW<br/>de capacidade MMGD]
    B --> C[10,08 milhões<br/>de unidades beneficiadas]
```

**Oportunidade analítica:** a combinação de município, fonte e ano de conexão em `fct_geracao_distribuida.csv` permite localizar mercados em aceleração e comparar a adoção de tecnologias entre regiões.

### 7.5 O que os dados permitem decidir

| Sinal encontrado | Aplicação possível |
|---|---|
| 84,85% da capacidade operacional classificada como renovável | acompanhar diversificação e exposição tecnológica |
| 90,6 GW no pipeline de expansão | monitorar execução de projetos e pressão futura sobre infraestrutura |
| liderança de MG, SP, PA, BA e PR | priorizar análises regionais e investimentos complementares |
| 4,85 milhões de empreendimentos MMGD | segmentar mercados e medir difusão da geração distribuída |
| 10,08 milhões de unidades beneficiadas | dimensionar alcance econômico e social do segmento |

### Limites da interpretação

Os indicadores representam retratos cadastrais, não energia efetivamente produzida. Potência instalada e outorgada não devem ser confundidas com geração em MWh. SIGA e MMGD permanecem separados porque não foi assumida ausência de sobreposição entre os cadastros. Como as fontes são atualizadas, novas execuções podem produzir valores diferentes.
