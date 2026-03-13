# An LLM-Powered Prompt Router for Intent Classification
This project is a small AI service that routes user messages to different expert personas (code helper, data analyst, writing coach, career advisor) using a two‑step LLM process: classify, then respond.

The goal is to show how real AI apps avoid one giant prompt and instead use intent‑based routing with specialized system prompts.
​

### Features
Four expert system prompts stored in a separate config file (app/prompts.py):
code, data, writing, career.
​

#### classify_intent(message):

* Calls a small LLM model to detect user intent.
* Returns JSON: {"intent": "...", "confidence": float}.
* Safely handles malformed / non‑JSON responses by defaulting to {"intent": "unclear", "confidence": 0.0}.
* route_and_respond(message):
* Uses the intent to pick the right expert persona.
* If intent is unclear (or confidence below threshold), asks a clarifying question instead of guessing.
* Logs every request and response to route_log.jsonl (JSON Lines).
* Manual override: users can prefix messages with @code, @data, @writing, or @career to skip classification.
* CLI interface for easy testing.
* Dockerfile and docker‑compose for containerized runs.

### Project Structure
```
intent-router/
  app/
    __init__.py
    prompts.py       # expert system prompts (personas)
    router.py        # classifier, router, logging
    main.py          # CLI entrypoint
  Dockerfile
  docker-compose.yml
  requirements.txt
  .env.example
  route_log.jsonl    # log file (created/updated by app)
  README.md
  ```
### Design Overview
1. Expert System Prompts
The file app/prompts.py defines a dictionary EXPERT_PROMPTS with four personas: code, data, writing, and career.
Each value is a short paragraph (3–6 sentences) that fixes the assistant’s role, tone, and output style. This keeps prompts configurable and out of the routing logic, as required by the assignment.
​
2. Intent Classification
The function classify_intent(message: str) lives in app/router.py.
​
* It calls a small LLM model (e.g., gpt-4.1-mini) with a strict system prompt that says:
* Choose exactly one label: code, data, writing, career, unclear.
* Return only a JSON object with keys "intent" and "confidence".
* It parses the LLM’s reply using _safe_parse_classifier_response.
* If parsing fails (malformed or non‑JSON) or the label is unknown, it returns:
  
``json
{ "intent": "unclear", "confidence": 0.0 }
``

If the user starts the message with a manual override like @code, the classifier:

* Directly returns that label with confidence = 1.0.
* Removes the prefix from the message so the expert sees just the real text.
​
1. Routing and Response Generation
* The function route_and_respond(user_message: str) is the main orchestrator.
* Calls classify_intent to get intent and confidence.
* Applies a confidence threshold (e.g., 0.7).
* If confidence is below the threshold, it treats the message as unclear.
* If intent == "unclear":
Returns a fixed clarifying question:
“Are you mainly asking for help with coding, data analysis, writing, or career advice?”

Otherwise:
* Looks up the system prompt EXPERT_PROMPTS[intent].
* Calls a larger model (e.g., gpt-4.1) with that prompt and the user’s message.
* Returns the generated answer text.
* This cleanly separates classification from generation and ensures unclear cases are handled safely instead of silently routing to a default persona.

4. Logging (JSON Lines)
* Every call to route_and_respond ends with _log_route(...).
* Appends one JSON object per line to route_log.jsonl.
* Each log entry has:

timestamp (UTC ISO‑8601),
intent,
confidence,
user_message,
final_response.

* This makes it easy to audit routing behavior later or feed logs into analytics tools.
​

##### Prerequisites
* Python 3.11+
* Docker and Docker Compose (for container run)
* An OpenAI API key (or compatible key)
* How to get an OpenAI key:
-Create an account at https://platform.openai.com and log in.
-Go to API Keys page.
-Click Create new secret key and copy the value (starts with sk-).
​
* Setup (Local Python)
Clone the repo and open a terminal in the project folder:

``bash
cd intent-router
``
Create a virtual environment (optional but recommended):

``bash
python -m venv .venv
``
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# Linux / macOS:
# source .venv/bin/activate
* Install dependencies:

``bash
pip install -r requirements.txt
``
* Create a .env file from the example:

``bash
cp .env.example .env   # Windows PowerShell: Copy-Item .env.example .env
``
* Edit .env and put your real key:

``text
OPENAI_API_KEY=sk-XXXXXXXXXXXXXXXXXXXXXXXXXXXX
``
* Set the environment variable in your shell (if needed):
* In the same terminal where you will run the app:

```powershell
# Windows PowerShell: read from .env and export OPENAI_API_KEY
$env:OPENAI_API_KEY = "$(Get-Content .env | Select-String 'OPENAI_API_KEY' | ForEach-Object { ($_ -split '=',2)[1].Trim() })"
```
(On many systems you can also set OPENAI_API_KEY globally in your OS.)

* Running the Application (Local)
From the project root, with venv active and OPENAI_API_KEY set:

``bash
python -m app.main
``
You should see:

``text
Intent Router CLI (type 'quit' to exit)
``
Now type messages, for example:

``text
how do i sort a list of objects in python?
``
The app will classify this as code and respond with a short explanation and Python code using sorted() with a key function.
​

Type quit to exit.

* Running with Docker
Build and run
Ensure .env exists with your OPENAI_API_KEY.

From the project root:

``bash
docker compose up --build
``
You should see logs similar to:

``text
intent-router  | Intent Router CLI (type 'quit' to exit)
``
To interact with the CLI (if not already attached), open another terminal and run:

``bash
docker attach intent-router
``
Type your messages, for example:

``text
what's the average of these numbers: 12, 45, 23, 67, 34
``
Exit from inside the container CLI with:

``text
quit
``
Stop the container:

``bash
docker compose down
``
View logs inside the container
``bash
docker exec -it intent-router cat /app/route_log.jsonl
``
You’ll see one JSON object per line, each including the intent and final response.

### Testing the Router
Use these example messages (from the assignment) to verify behavior:

* how do i sort a list of objects in python?
* explain this sql query for me
* This paragraph sounds awkward, can you help me fix it?
* I'm preparing for a job interview, any tips?
* what's the average of these numbers: 12, 45, 23, 67, 34
* Help me make this better
* I need to write a function that takes a user id and returns their profile, but also i need help with my resume.
* hey
* Can you write me a poem about clouds?
* Rewrite this sentence to be more professional.
* I'm not sure what to do with my career.
* what is a pivot table
* fxi thsi bug pls: for i in range(10) print(i)
* How do I structure a cover letter?
* My boss says my writing is too verbose.

##### Expected patterns:

* Clear coding questions → code persona.
* Data/statistics questions → data persona.
* Text quality questions → writing persona.
* Job/career questions → career persona.
* Very vague or off‑topic questions → unclear with a clarifying question.

###### Manual Override Examples
You can force a persona by prefixing with @intent:

* @code fix this bug: for i in range(10) print(i)
* @data explain what a pivot table is
* @writing This sentence feels weird, what's wrong with it?
* @career I want to move from support to backend development, what path should I follow?

In these cases, classification is skipped and the specified expert is used directly.

##### Logging Format
route_log.jsonl contains entries like:

``json
{"timestamp": "2026-03-13T06:50:00.123456Z",
 "intent": "code",
 "confidence": 0.94,
 "user_message": "how do i sort a list of objects in python?",
 "final_response": "...."}
 ``
Each line is independent JSON, suitable for tools that read JSON Lines (jq, Python scripts, etc.).
​

### Notes and Limitations
This project uses OpenAI models via the official openai Python SDK and assumes the API is reachable from the machine running the code.
​

#### For production use, we would likely:

* Add HTTP endpoints (e.g., with FastAPI or Flask).
* Improve error handling and timeouts.
* Secure the API key with a secrets manager instead of plain environment variables.