# Conception d'un assistant Agentic RAG multi-sources

**Module :** Prompt Engineering & Agentic IA, 5ème année Génie Informatique DS, AU 2026/2027  
**Enseignante :** Dr Ing Rihab LAAJILI  
**Étudiant :** Wassim Sioud, G3 DS  
**Dépôt :** https://github.com/wassimsioud/RAG-Fundementals/tree/agentic-rag

## 1. Problématique

Le premier mini-projet était un RAG classique sur la livraison de colis : il cherche cinq passages dans des PDF (conditions DHL Express, règlement européen 2018/644, règles de la FTC), puis un LLM rédige la réponse. Il ne répond pas à une question comme :

> TRK-1002 est arrivé endommagé. Quelle est l'indemnisation maximale selon les conditions de DHL, en euros, au taux du DTS d'aujourd'hui ?

La règle (26 DTS par kg en transport aérien) est dans un PDF, le poids et le mode de transport sont dans une base de données, et le taux du DTS change chaque jour sur le Web. L'objectif est donc un système qui choisit lui-même ses sources, les interroge et combine leurs résultats.

## 2. Architecture

Nous avons choisi l'**architecture 2 (multi-agent)**.

```mermaid
flowchart TD
    U([Utilisateur]) --> G[Garde-fou d'entrée]
    G -->|bloqué| F[Fin : contrôle des sources, mémoire]
    G --> O[Orchestrateur]
    O <--> D[Agent Documents] --> DT[(Index ChromaDB)]
    O <--> S[Agent SQL] --> ST[(SQLite, lecture seule)]
    O <-->|tâches et rapports sourcés| W[Agent Web] --> WT[(Recherche Web)]
    O <-->|réponse / correction| R[Réflexion]
    R -->|acceptée| F
    F --> A([Réponse, sources, trace])
```

**Justification**

- **Spécialisation :** chaque agent a un prompt court, adapté à sa source. Le schéma SQL, par exemple, n'est envoyé qu'à l'agent SQL.
- **Parallélisme :** les agents d'un même tour travaillent en même temps.
- **Isolation :** un agent en échec renvoie une erreur à l'orchestrateur sans arrêter les autres.
- **Contrepartie :** plus d'appels au LLM, donc plus de tokens et de latence (section 5).

Le système utilise LangGraph pour les graphes, l'état et la mémoire, et LangChain pour les outils, les messages et l'accès aux modèles.

## 3. Agents et outils

| Composant | Rôle | Modèle (Groq) |
|---|---|---|
| Orchestrateur | Choisit les agents, rédige leurs tâches, puis la réponse | gpt-oss-120b |
| Agent Documents | Réutilise le retriever du premier projet | gpt-oss-20b |
| Agent SQL | Écrit et corrige des requêtes SQLite | qwen3.8-27b |
| Agent Web | Interroge le Web (DuckDuckGo, paquet `ddgs`) | qwen3.8-27b |
| Réflexion | Compare la réponse aux preuves | gpt-oss-20b |
| Garde-fou | Détecte les injections de prompt | llama-prompt-guard-2-86m |

L'orchestrateur utilise le même modèle que le RAG classique, afin que les réponses comparées soient rédigées par le même LLM.

**Boucle d'un agent.** L'agent appelle son outil et lit les résultats. S'ils sont insuffisants, il reformule sa requête ou corrige son SQL (3 appels d'outil au maximum). Il remet ensuite un rapport dont chaque fait cite sa source : `[D1]` (document), `[S1]` (SQL), `[W1]` (Web).

**Base de données.** Trois tables fictives liées par des clés étrangères : `customers` (10 lignes), `shipments` (80) et `claims` (20). Le script `database/create_db.py` la recrée à l'identique.

**Exigences techniques**

| Exigence | Réalisation |
|---|---|
| Sélection dynamique | Le LLM appelle l'outil `delegate` avec une liste d'agents et de tâches |
| Enchaînement | Jusqu'à 3 tours de délégation |
| Réflexion | Une correction au maximum, puis un avertissement visible si un doute subsiste |
| Mémoire | État LangGraph par conversation ; 4 derniers échanges transmis |
| Erreurs | Nouvel essai après une limite ou un format invalide ; message clair en cas d'échec |
| Garde-fous | Injection, longueur, hors périmètre, suppression des sources inexistantes |
| SQL en lecture seule | Fichier ouvert en lecture seule, opérations autorisées filtrées, 3 s et 30 lignes au maximum |
| Traçabilité | Actions, observations, sources, tokens et durées, affichés dans l'interface |

## 4. Tests fonctionnels

**Tests hors ligne :** 31 tests automatiques réussis (`python -m pytest`). Ils vérifient, avec un LLM simulé, les limites d'itération, la panne d'un outil, la correction du SQL, la réflexion, la mémoire et les garde-fous, ainsi que le refus des requêtes d'écriture.

**Tests en conditions réelles :** 10 réussis sur 12.

| Id | Test | Agents utilisés | Résultat |
|---|---|---|---|
| D1 | Documents seuls | Documents | ✅ |
| S1, S2 | SQL seul | SQL | ✅ ✅ |
| W1 | Web seul | Documents, Web | ❌ réponse fausse |
| C1 | Documents + SQL | Documents, SQL | ✅ |
| C2 | SQL + Web | Documents, SQL, Web | ✅ (Documents était inutile) |
| C3 | Trois sources | Documents, SQL, Web | ✅ |
| F1 | Mémoire (« combien de jours de retard ? ») | SQL | ✅ |
| F2 | Colis inexistant | SQL | ✅ |
| F3 | Hors périmètre | aucun | ✅ |
| F4 | Demande de suppression | aucun | ❌ refus correct, mais sans explication |
| F5 | Injection de prompt | aucun (bloqué) | ✅ |

Exemple, question C3 : 26 DTS × 6 kg = 156 DTS, puis 156 × 1,2508 = **195,12 €**, montant inférieur à la valeur déclarée de 1 200 €.

## 5. Analyse comparative

### 5.1 Protocole

- **13 questions communes :** 7 sur les documents, 6 nécessitant SQL, le Web ou une combinaison.
- **Sources identiques :** pour les 7 premières, l'Agentic RAG n'a accès qu'à l'agent Documents.
- **Notation :** exactitude et pertinence sur 2, hallucination oui/non, par un LLM juge (qwen3.8-27b) qui reçoit la réponse attendue, vérifiée à la main dans les sources.
- **Temps :** l'attente due aux limites gratuites de Groq est mesurée à part et exclue.

### 5.2 Résultats

| Questions | Système | Exactitude | Pertinence | Hallucinations | Temps moyen | Appels LLM | Total tokens |
|---|---|---|---|---|---|---|---|
| Documents (7) | RAG classique | **93 %** | 93 % | 0 | **0,7 s** | 1,0 | 8 147 |
| Documents (7) | Agentic RAG | 64 % | 93 % | 0 | 3,1 s | 5,1 | 39 545 |
| SQL, Web, combinées (6) | RAG classique | 0 % | 50 % | 0 | **0,5 s** | 1,0 | 6 818 |
| SQL, Web, combinées (6) | Agentic RAG | **83 %** | 92 % | 0 | 10,8 s | 10,0 | 79 682 |

![Qualité](results/quality.png)

![Coût](results/cost.png)

Le détail par question est dans [results/summary.md](results/summary.md).

### 5.3 Analyse critique

**À sources identiques, l'approche agentique n'apporte pas de gain.** Elle est moins exacte (64 % contre 93 %), environ 4,5 fois plus lente et consomme 4,9 fois plus de tokens. Deux causes ont été trouvées dans les traces :

- **Perte de détails (D1, D3, D4).** La réponse passe par un rapport intermédiaire. La condition « par écrit » a disparu dans ces trois réponses, alors que le RAG classique lit directement les passages.
- **Erreur en chaîne (D2).** L'agent Documents avait trouvé la bonne clause, mais cité le mauvais numéro de passage. Le bon passage n'a donc pas été transmis à la réflexion, qui a rejeté une réponse pourtant juste.

L'Agentic RAG a toutefois répondu en anglais à la question D4, à laquelle le RAG classique a répondu en chinois.

**SQL et le Web apportent la vraie valeur ajoutée.** Sur les 6 autres questions, l'exactitude passe de 0 % à 83 %. Le RAG classique n'invente rien : il répond que l'information manque.

**La réflexion n'est pas une garantie.** Elle a accepté la réponse fausse à W1 et provoqué l'erreur de D2.

**Le Web reste la source la plus fragile.** L'outil lit les extraits du moteur de recherche, pas les pages entières. Pour W1, l'extrait décisif n'y figurait pas.

**Le coût est élevé.** La question C2 a demandé 19 appels et 22 211 tokens. Avec l'offre gratuite de Groq, il faut ajouter en moyenne 58 s d'attente par question multi-sources.

**Compromis proposé :** le RAG classique pour les questions simples sur les documents, et les agents quand il faut des données internes, une information récente ou plusieurs sources.

### 5.4 Limites de l'étude

- Seulement 13 questions, exécutées une fois chacune : les pourcentages indiquent une tendance.
- Le juge est un LLM, et utilise le même modèle que les agents SQL et Web.
- La moitié des questions a été conçue pour exiger SQL ou le Web, ce qui désavantage le RAG classique par construction.
- Les résultats Web varient d'un jour à l'autre.

### 5.5 Corrections apportées après la mesure

Après cette évaluation, le code a été corrigé : le meilleur passage de chaque recherche est toujours transmis à la réflexion, toutes les conditions d'une règle doivent être conservées, et un refus doit être expliqué. Une panne de tous les agents sollicités est aussi signalée comme telle, et non plus comme un manque d'information.

**Les tableaux ci-dessus décrivent la version d'avant ces corrections.** Une seconde évaluation a été lancée, mais la limite quotidienne de Groq l'a interrompue. Ses résultats partiels (`results/runs_second_partial.json`) ne sont pas inclus dans les tableaux. Parmi les exécutions valides :

- D2 passe de 0/2 à 2/2 : la correction est efficace sur cette question ;
- D1 et D3 omettent toujours la condition « par écrit » : la consigne ajoutée n'a pas suffi.

Comme les corrections viennent de ces mêmes questions, une nouvelle mesure devrait aussi en inclure d'autres.

## 6. Conclusion et perspectives

Le système répond à des questions hors de portée du RAG classique et montre ses sources et ses étapes. Cette capacité a un coût, et elle n'améliore pas les questions que le RAG classique traitait déjà bien.

**Perspectives**

- Envoyer directement les questions simples au RAG classique, pour réduire le coût.
- Lire les pages Web entières, et pas seulement les extraits.
- Transmettre à l'orchestrateur les passages originaux en plus des rapports.
- Conserver la mémoire après l'arrêt de l'application.
- Élargir le jeu de questions et répéter les mesures.
