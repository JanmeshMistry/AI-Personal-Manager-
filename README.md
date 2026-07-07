# AI PM Assistant

A simple tool that takes messy meeting notes and pulls out structured tasks using Groq's LLM API. Tasks get saved to a local SQLite database where you can filter, edit, and export them.

## Getting started

1. Install the requirements:
   ```
   pip install -r requirements.txt
   ```

2. Create a `.env` file with your Groq API key (get one from [console.groq.com](https://console.groq.com)):
   ```
   GROQ_API_KEY=your-key-here
   ```

3. Start the server:
   ```
   python app.py
   ```

4. Go to http://localhost:5000

## Usage

- Paste your meeting notes or raw text into the box and hit **Extract Tasks**
- The AI will pull out tasks with descriptions, owners, due dates, and priority levels
- Review them, make any edits, then click **Add All to Task List** to save
- You can filter by owner, status, or priority in the task list
- Click on any field in the table to edit inline (changes save automatically)
- **Export CSV** downloads everything as a spreadsheet

## Tech stack

- **Backend**: Flask + SQLite
- **AI**: Groq API (llama-3.3-70b-versatile)
- **Frontend**: Vanilla HTML/CSS/JS

## Notes

- The database (`tasks.db`) is created automatically on first run
- You only need the API key for extracting tasks — viewing/editing/exporting works without it
