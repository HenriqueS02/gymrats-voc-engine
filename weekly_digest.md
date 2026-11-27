# 🐀 GymRats — Weekly Product Feedback Digest (BR)
_Gerado em 2026-11-27 07:51 UTC | Classificação IA: `gemini/gemini-3.6-flash` | Agregação 100% determinística em Python_

---

## 📊 1. Pulso Geral das Lojas (Base Bruta — Pré-Filtro)
- **Consolidado BR:** **220 reviews** | Nota média **4.09★** | 1–2★: **42 (19.1%)**
- **Google Play BR:** **120 reviews** | Nota média **4.27★** | 1–2★: **17 (14.2%)**
- **App Store BR:** **100 reviews** | Nota média **3.87★** | 1–2★: **25 (25.0%)**
- **Amostra analisada (>= 15 chars):** **154 reviews** (Android: 71 | iOS: 83)

---

## 🧭 2. Distribuição por Categoria de Produto
| Categoria | Total | % | Android | iOS |
|---|---:|---:|---:|---:|
| 🚨 **Critical Bug** (`critical_bug`) | 36 | 23.4% | 18 | 18 |
| ⚠️ **Churn Signal** (`churn_signal`) | 1 | 0.6% | 0 | 1 |
| 🧱 **Retention Friction** (`retention_friction`) | 15 | 9.7% | 6 | 9 |
| 💳 **Monetization / Pro** (`monetization_pro`) | 7 | 4.5% | 2 | 5 |
| 💡 **Feature Request** (`feature_request`) | 22 | 14.3% | 8 | 14 |
| 💚 **Praise / Core Value** (`praise_core_value`) | 73 | 47.4% | 37 | 36 |

## 🔥 3. Sinais de Risco, Severidade & Monetização (Pro)
- **Severidade:** 🔴 Critical: **15** (9.7%) | 🟠 High: **26** (16.9%) | 🟡 Medium: **28** (18.2%) | 🟢 Low: **85** (55.2%)
- **Radar de Churn:** Alto: **28** (18.2%) | Médio: **17** (11.0%) | **Alto + Médio: 45 (29.2%)**
- **Menções ao GymRats Pro / Monetização:** **10 reviews (6.5%)** (8 com nota 1–2★)

## 🏷️ 4. Top Tags de Fricção / Problemas
- `photo_upload` (9) · `ui_navigation` (6) · `feature_request` (6) · `challenge_rules` (5) · `paywall` (4) · `crash` (4) · `music_integration` (3) · `post_workout` (3) · `challenge_ranking` (2) · `pro_pricing` (2)

## 📱 5. Versões com Mais Incidentes (Bugs Críticos ou 1–2★)
- **iOS `v2026.2.22`**: 17 ocorrências
- **Android `v2026.10.1`**: 6 ocorrências
- **iOS `v2026.8.13`**: 5 ocorrências
- **Android `v2026.10.12`**: 4 ocorrências
- **Android `v2026.10.27`**: 3 ocorrências
- **Android `v2026.9.25`**: 3 ocorrências

---

## 🗣️ 6. Evidências Priorizadas por Categoria

### 🚨 Bugs Críticos (P0/P1) (36 reviews)
- **[Android | 5★ | v2026.9.25 | 2026-09-28 | sev:critical | churn:high]** App fecha sozinho continuamente e falha ao sincronizar atividades do Samsung Health. (`crash`, `samsung_health_sync`)
  > "Apresenta falhas continuamente no galaxy s26 ultra. Não está sincronizando as atividades do Samsung health e fecha o tempo todo."
- **[iOS | 1★ | v2026.2.22 | 2026-05-07 | sev:critical | churn:high]** O aplicativo fecha sozinho a todo momento inviabilizando o uso. (`crash`, `app_close`)
  > "Bugado — O aplicativo fecha todo momento."
- **[Android | 1★ | v2026.11.7 | 2026-11-09 | sev:critical | churn:high]** Câmera parou de funcionar próximo ao término de um desafio de 90 dias. (`camera_bug`, `challenge_progress`, `photo_upload`)
  > "a câmera parou faltando 12 dias pra acaba o desafio de 90 dias"
- **[Android | 1★ | v2026.10.12 | 2026-11-07 | sev:critical | churn:high]** Erro impede a realização e contabilização do check-in de treino. (`checkin_error`, `workout_log`)
  > "aplicativo zoado. não me permite contabilizar o check in"
- **[Android | 1★ | v2026.10.27 | 2026-11-06 | sev:critical | churn:high]** Falha de login e incompatibilidade no modelo Xiaomi Pocophone F7. (`login_error`, `device_compatibility`, `xiaomi`)
  > "Não roda no xiaomi pocophone F7. tento fazer o login e não vai, tenho Kaspersky tbm"

### ⚠️ Sinais de Churn (1 reviews)
- **[iOS | 1★ | v2026.2.22 | 2026-05-22 | sev:critical | churn:high]** Usuário desinstalou o app pois ele fecha sozinho ao tentar visualizar outros desafios. (`crash`, `uninstall`, `challenge_view`)
  > "App ruim — Acabei de baixar pela primeira vez 22/05/2026 e já desinstalei. Entro no app e quando clico em mais para olhar outros desafios ele fecha sozinho o aplicativo, já tentei umas 10x! Eu ein, melhorem…"

### 🧱 Fricção de Retenção / UX (15 reviews)
- **[Android | 1★ | v2026.10.12 | 2026-10-19 | sev:high | churn:high]** Insatisfação com regras de competição que permitem fotos da galeria e fraudes nos resultados. (`challenge_rules`, `gallery_upload`, `cheat_prevention`)
  > "aplicativo não tem um política correta para competição, pois não deveria permitir fotos direto da galeria, pois estou em competição e os participantes usa IA para alterar valores das colorias"
- **[iOS | 2★ | v2026.2.22 | 2026-03-30 | sev:high | churn:high]** Relata falta de resposta da equipe de suporte ao cliente. (`customer_support`, `no_response`)
  > "Falta de suporte — Enviei uma mensagem para o suporte e não respondem"
- **[iOS | 1★ | v2026.2.22 | 2026-07-15 | sev:high | churn:medium]** Relata atritos de UX na seleção de datas, fotos e perda de posição de rolagem. (`ui_navigation`, `date_picker`, `photo_selection`)
  > "Problemas — O select que abre pra selecionar as datas da atividade e tempo de duração ficam fechando sozinho, o que me faz evitar bastante de utilizar;  Quand desco pra ver as atividades e alterno para outro app (o de..."
- **[iOS | 3★ | v2026.11.13 | 2026-11-16 | sev:high | churn:medium]** Dificuldade para localizar o botão de salvar atividade após atualização de interface. (`ui_navigation`, `save_activity`, `calendar_home`)
  > "Dúvida — Gente, sumiu o botão no iPhone de salvar uma atividade! Antes ficava na home do calendário e agora não sei onde foi parar, procurei em tudo que é tela e sumiu. 😭 mudou a forma de subir as atividades? Eu não f..."
- **[Android | 1★ | v2026.10.1 | 2026-10-09 | sev:medium | churn:medium]** Usuário relata que até o momento o aplicativo não tem sido motivacional. (`lack_of_motivation`, `user_experience`)
  > "até agora nada motivacional"

### 💳 Monetização & GymRats Pro (7 reviews)
- **[iOS | 1★ | v2026.2.22 | 2026-03-05 | sev:critical | churn:high | 💳 Pro]** Falha no processo de cancelamento de plano com loop de reenvio de código de confirmação. (`cancellation_error`, `subscription_cancel`, `verification_code`)
  > "Horrível para cancelar — Mandei mil código e sempre pede pra reenviar mesmo fazendo tudo certo."
- **[iOS | 1★ | v2026.2.22 | 2026-05-07 | sev:high | churn:high | 💳 Pro]** Critica os limites da conta gratuita e a falta de valor percebido no plano pago. (`pro_pricing`, `paywall`, `group_limit`, `value_proposition`)
  > "Benefícios? — A conta paga é ridícula. Um absurdo cobrar para esses “”benefícios””. Não tem vantagem alguma, as pessoas pagam apenas para poder participar de mais grupos ao mesmo tempo. Assim como é um absurdo permiti..."
- **[Android | 1★ | v2026.11.7 | 2026-11-08 | sev:high | churn:high | 💳 Pro]** Reclamação sobre impossibilidade de usar recursos sem plano premium. (`paywall`, `pro_pricing`, `free_limitations`)
  > "n dá para fazer nada sem assinar o pacote premium"
- **[Android | 1★ | v2026.10.1 | 2026-10-03 | sev:high | churn:high | 💳 Pro]** Usuário do TotalPass não consegue ativar o benefício do plano Pro. (`totalpass_integration`, `pro_activation`, `pro_plan`)
  > "eu tenho total pass, tenho direito ao proe simplesmente não ativa,achei péssimo."
- **[iOS | 1★ | v2026.8.13 | 2026-08-17 | sev:high | churn:high | 💳 Pro]** Usuário relata impossibilidade de cancelar a inscrição ou assinatura. (`cancel_subscription`, `subscription`)
  > "Cancelamento de inscrição — Não consigo tirar a minha inscrição"

### 💡 Principais Pedidos de Feature (22 reviews)
- **[iOS | 3★ | v2026.2.22 | 2026-05-03 | sev:medium | churn:low]** Solicita funcionalidade para selecionar em quais grupos postar o check-in. (`ui_usability`, `group_selection`, `checkin_flow`)
  > "Melhorias — Precisam melhorar a usabilidade com uma funcionalidade simples de selecionar os grupos que eu quero postar"
- **[iOS | 4★ | v2026.11.7 | 2026-11-12 | sev:medium | churn:low]** Sugestão de integração do aplicativo com a plataforma Wellhub. (`wellhub_integration`, `app_sync`)
  > "Vincular apps — O aplicativo podia vincular com o Wellhub também, igual já faz com outros apps e aparelhos.  So falta isso para ser 5 ⭐️"
- **[iOS | 4★ | v2026.10.17 | 2026-10-21 | sev:medium | churn:low]** Solicitação de suporte a integração e check-in com o Gympass. (`gympass_integration`, `feature_request`)
  > "Gympass — Queremos saber quando vai ter integração com check in no Gynpaaaasss???????"
- **[Android | 4★ | v2026.10.1 | 2026-10-06 | sev:medium | churn:low]** Reclama sobre a impossibilidade de tirar fotos diretamente no app. (`photo_upload`, `camera_integration`)
  > "não dá pra tira foto direto do app"
- **[Android | 5★ | v2026.11.7 | 2026-11-15 | sev:medium | churn:low]** Solicitação para registrar o horário de início e fim das atividades. (`time_tracking`, `workout_metrics`)
  > "gostaria que fique registrado o horário de início e fim."

### 💚 Elogios ao Valor Central (73 reviews)
- **[Android | 5★ | v2026.11.17 | 2026-11-18 | sev:low | churn:none]** Elogio ao app por incentivar a prática de treinos em grupo. (`group_motivation`, `workout_incentive`)
  > "Incentiva o grupo a treinar seja a modalidade que for"
- **[Android | 5★ | v2026.11.16 | 2026-11-17 | sev:low | churn:none]** Elogio ao aplicativo por auxiliar no empenho e foco durante os treinos. (`workout_motivation`, `engagement`)
  > "Muito bom! O app ajuda melhorar o empenho nos treinos."
- **[Android | 5★ | v2026.11.16 | 2026-11-17 | sev:low | churn:none]** Recomendação do app devido à sua facilidade de uso. (`usability`, `recommendation`)
  > "aplicativo fácil de usar. super recomendo"
- **[Android | 5★ | v2026.11.7 | 2026-11-16 | sev:low | churn:none]** Usuário elogia a dinâmica do aplicativo. (`app_dynamics`, `praise`)
  > "tô adorando a dinâmica"
- **[Android | 5★ | v2026.11.7 | 2026-11-16 | sev:low | churn:none]** Avaliação positiva simples elogiando o aplicativo. (`praise`)
  > "otimo aplicativo"
