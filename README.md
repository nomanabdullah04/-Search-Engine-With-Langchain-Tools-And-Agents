# Nexus Lab Search Assistant

A Streamlit chat assistant that answers questions using Groq models and can search the web, Wikipedia, and arXiv. The app shows a live execution trace with tool activity and the duration of the latest response.

## Features

- Chat with a Groq model using a persistent conversation for the current Streamlit session.
- Select either `openai/gpt-oss-120b` or `openai/gpt-oss-20b` in the sidebar.
- Let the agent call web search, Wikipedia, and arXiv when useful.
- View the chat execution architecture and tool-call trace in the sidebar-controlled panel.
- Supply the Groq API key in the sidebar or through a local `.env` file.

## Requirements

- Python 3.9 or newer
- A Groq API key
- Internet access for the external search, Wikipedia, arXiv, and Groq services

## Setup

Create and activate a virtual environment from the project directory:

```bash
python -m venv .venv
```

On Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

On macOS or Linux:

```bash
source .venv/bin/activate
```

Install the project dependencies:

```bash
python -m pip install -r requirement.txt
```

`main.py` also imports Streamlit and `langchain-groq`. If they are not installed by the dependency file in your environment, install them with:

```bash
python -m pip install streamlit langchain-groq
```

## Configure the Groq API key

You can enter the key in the **Settings** section of the app sidebar. Alternatively, create a `.env` file in the project directory:

```dotenv
GROQ_API_KEY=your_groq_api_key
```

Keep `.env` private and do not commit your API key.

## Run

From the project directory, start the app:

```bash
streamlit run main.py
```

Open the local URL printed by Streamlit. Choose a Groq model, enter your API key if it is not configured in `.env`, and ask a question in the chat box. The assistant may use its web, Wikipedia, or arXiv tools. Use **Show Execution Architecture Panel** in the sidebar to show or hide the diagram and latest-turn trace.

## Project files

```text
main.py             Streamlit chat UI, Groq agent, search tools, and turn trace
style.py            Custom theme and footer rendering
footer.py           Standalone footer component
requirement.txt     Python dependencies
.streamlit/         Streamlit configuration
research/           Project research materials
```

The chat history and latest tool trace are kept in Streamlit session state and are not stored in a database. External search results can vary, and generated answers should be checked against their sources when accuracy matters.
