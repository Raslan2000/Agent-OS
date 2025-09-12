# AgentOS

AgentOS is an AI personal assistant designed to help you plan your day, manage your emails, and sync your tasks with Notion. It leverages a multi-agent architecture, with a central host agent that delegates tasks to specialized agents for Google Workspace (GSuite) and Notion.

## Features

- **Daily Planning**: Get a comprehensive plan for your day, including a stand-up summary.
- **Email Management**: Reads and summarizes your emails from Gmail.
- **Calendar Integration**: Checks your Google Calendar for upcoming events.
- **Notion Sync**: Saves your daily plans and summaries to your Notion workspace.
- **Web Interface**: A user-friendly web interface for interacting with the assistant.
- **Command-Line Interface**: A powerful CLI for advanced users and automation.

## Architecture

AgentOS is built on a multi-agent system:

- **Host Agent**: The central orchestrator that understands user requests and delegates tasks to the appropriate child agent.
- **GSuite Agent**: Specializes in interacting with Google Workspace applications like Gmail and Google Calendar.
- **Notion Agent**: Handles all interactions with the Notion API, such as creating and updating pages.

## Getting Started

### Prerequisites

- Python 3.13+
- [Google Cloud SDK](https://cloud.google.com/sdk/docs/install)
- An active Google Cloud Project with the Gmail and Google Calendar APIs enabled.
- A Notion integration token.

### Installation

1. **Clone the repository:**

   ```bash
   git clone https://github.com/your-username/agent-os.git
   cd agent-os
   ```

2. **Create a virtual environment and install dependencies:**

   ```bash
   python -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

3. **Set up environment variables:**

   Create a `.env` file in the project root and add the following:

   ```
   GOOGLE_API_KEY="your-google-api-key"
   NOTION_API_KEY="your-notion-integration-token"
   ```

4. **Configure Google Authentication:**

   Follow the instructions in the [Google Cloud authentication documentation](https://cloud.google.com/docs/authentication/end-user) to create and download your OAuth 2.0 client credentials. Save the file as `credentials.json` in the `credentials` directory.

### Running the Application

1. **Start the agents:**

   ```bash
   python scripts/start_agents.py
   ```

2. **Use the CLI or the Web UI:**

   - **CLI**:
     ```bash
     agentos --help
     agentos plan
     ```

   - **Web UI**:
     ```bash
     streamlit run ui/app.py
     ```

## Project Structure

```
├───.env                # Environment variables
├───cli.py              # Command-line interface
├───ui/app.py           # Web user interface
├───host_agent/         # Host agent implementation
├───gsuite_agent/       # GSuite agent implementation
├───notion_agent/       # Notion agent implementation
├───scripts/            # Scripts for starting agents, etc.
├───requirements.txt    # Project dependencies
└───README.md           # This file
```

## Contributing

Contributions are welcome! Please feel free to submit a pull request or open an issue.

## License

This project is licensed under the MIT License. See the `LICENSE` file for details.
