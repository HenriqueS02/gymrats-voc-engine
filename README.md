# 🐀 GymRats Voice-of-Customer Engine

Pipeline em Python para coletar reviews reais do app **GymRats** nas lojas brasileiras (**Google Play BR** e **App Store BR**), classificar o feedback com IA em **JSON estrito** (schema Pydantic) e gerar um **Weekly Product Feedback Digest** com agregação **100% determinística em Python** — pronto para publicação no Slack.

## Arquitetura do Pipeline

```text
Google Play BR (120 reviews, Sort.NEWEST) ──┐
                                            ├──► extract_reviews.py
App Store BR (RSS páginas 1 e 2, 100 rev.) ─┘         │
                                                      ├─► gymrats_reviews_raw.json   (base bruta + métricas por loja)
                                                      └─► gymrats_reviews_clean.json (reviews >= 15 caracteres)
                                                                      │
                                                                      ▼
                                                            analyze_digest.py
                                               (lotes de 25 · JSON estrito Gemini/OpenAI ·
                                                contagem e agregação 100% em Python)
                                                                      │
                                                      ├─► gymrats_reviews_classified.json
                                                      ├─► weekly_digest.md (formatado para Slack)
                                                      └─► Slack Incoming Webhook (opcional)
```

### Princípios de Design
- **Descoberta automática e validada de IDs:** localiza e valida o app oficial da `Avocado Apps, LLC` na Google Play (`com.hasz.gymrats.app`) e na App Store (`1453444814`).
- **Métricas brutas sem viés:** total de reviews, nota média e `% de 1–2★` são calculados **antes** de qualquer filtro de tamanho de texto.
- **LLM apenas para classificação semântica:** cada review é classificado em JSON estrito (`category`, `severity`, `tags`, `mentions_pro`, `churn_risk`, `concise_summary`), com recuperação automática de IDs ausentes e fallback de modelos Gemini.
- **Agregação 100% determinística em Python:** nenhuma soma, percentual, cross-tab Android vs iOS ou ranking de versões é delegado à LLM.

## Como Rodar Localmente

### 1. Pré-requisitos e Setup

```bash
python3 -m venv .venv
source .venv/bin/activate   # No Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Etapa 1 — Extração Real das Lojas

Não exige chave de API:

```bash
python extract_reviews.py
```

Gera:
- `gymrats_reviews_raw.json`: base completa normalizada (`id`, `store`, `rating`, `date`, `app_version`, `thumbs_up`, `text`) e estatísticas brutas por loja.
- `gymrats_reviews_clean.json`: reviews com `>= 15` caracteres filtrados para análise de produto.

### 3. Etapa 2 — Classificação com IA & Weekly Digest

Copie o template de variáveis de ambiente e adicione **pelo menos uma chave de IA** (`GEMINI_API_KEY` ou `OPENAI_API_KEY`):

```bash
cp .env.example .env
```

Edite o `.env`:

```env
GEMINI_API_KEY=sua_chave_aqui
# ou OPENAI_API_KEY=sua_chave_aqui
LLM_PROVIDER=auto
SLACK_WEBHOOK_URL=
```

Execute a classificação e geração do digest:

```bash
python analyze_digest.py
```

Gera:
- `gymrats_reviews_classified.json`: classificação estruturada por review + bloco completo de agregação determinística.
- `weekly_digest.md`: resumo semanal formatado para Slack. Caso `SLACK_WEBHOOK_URL` esteja preenchida no `.env`, o script também envia o digest diretamente ao canal configurado.

## Categorias de Classificação

| Categoria | Descrição |
|---|---|
| `critical_bug` | Crashes, erros de login/upload/sync, câmera ou recursos quebrados |
| `churn_signal` | Intenção explícita de abandonar, desinstalar ou migrar de app |
| `retention_friction` | Atritos de UX, navegação, lentidão, regras de desafio ou suporte |
| `monetization_pro` | Paywall, preço, cancelamento ou ativação do GymRats Pro |
| `feature_request` | Pedidos de novas funcionalidades ou integrações (ex.: Wellhub/Gympass) |
| `praise_core_value` | Elogios ao valor central (motivação em grupo, gamificação, facilidade) |

## Segurança

- Nunca versione o arquivo `.env` (já listado no `.gitignore`).
- Use apenas `.env.example` como referência pública das variáveis necessárias.
