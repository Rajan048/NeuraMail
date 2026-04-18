# 🎤 Voice-Controlled Email Sorter

A Python application that allows you to manage your Gmail inbox using voice commands. Speak naturally, and the system will understand your intent and perform Gmail operations like showing emails, deleting promotional mails, starring important messages, and composing new emails.

## ✨ Features

- 🎙️ **Voice Input**: Speak commands naturally using your microphone
- 🧠 **NLP Intent Detection**: Understands natural language commands
- 📧 **Gmail Integration**: Full Gmail API support for email management
- ⭐ **Smart Operations**: Show, delete, star, and compose emails
- 🎨 **Beautiful CLI**: Rich console output with colors and tables
- 🔊 **Voice Feedback**: Optional text-to-speech responses

## 📋 Requirements

- Python 3.7 or higher
- Microphone (for voice input)
- Google Cloud account with Gmail API enabled
- OAuth 2.0 credentials from Google Cloud Console

## 🚀 Installation

### 1. Clone or Download the Project

```bash
cd voice_email_sorter
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

**Note for Windows users**: If `pyaudio` installation fails, you may need to install it manually:
```bash
pip install pipwin
pipwin install pyaudio
```

**Note for Linux users**: You may need to install system dependencies:
```bash
sudo apt-get install portaudio19-dev python3-pyaudio
```

### 3. Set Up Google Cloud OAuth Credentials

#### Step 1: Create a Google Cloud Project

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project or select an existing one
3. Enable the **Gmail API**:
   - Navigate to "APIs & Services" > "Library"
   - Search for "Gmail API"
   - Click "Enable"

#### Step 2: Create OAuth 2.0 Credentials

1. Go to "APIs & Services" > "Credentials"
2. Click "Create Credentials" > "OAuth client ID"
3. If prompted, configure the OAuth consent screen:
   - Choose "External" (for personal use)
   - Fill in required fields (App name, User support email, Developer contact)
   - Add scopes: `https://www.googleapis.com/auth/gmail.modify`, `https://www.googleapis.com/auth/gmail.send`, `https://www.googleapis.com/auth/gmail.compose`
   - Add your email as a test user
4. Create OAuth client ID:
   - Application type: **Desktop app**
   - Name: "Voice Email Sorter" (or any name)
   - Click "Create"
5. Download the credentials JSON file
6. Rename it to `credentials.json` and place it in the `voice_email_sorter/` directory

### 5. Verify Project Structure

Your project should look like this:

```
voice_email_sorter/
├── main.py
├── nlp_intent.py
├── gmail_manager.py
├── requirements.txt
├── credentials.json       # Your OAuth credentials (from Google Cloud)
├── token.json             # Auto-generated after first login
└── README.md
```

## 🎯 Usage

### Run the Application

```bash
python main.py
```

### First Run

1. The application will open a browser window for OAuth authentication
2. Sign in with your Google account
3. Grant permissions to access Gmail
4. The `token.json` file will be created automatically
5. You're ready to use voice commands!

### Voice Commands

The application supports the following types of commands:

#### 📬 Show Emails
- "Show unread emails"
- "Display promotional mails"
- "List social emails"
- "Get starred emails"

#### 🗑️ Delete Emails
- "Delete all promotional mails"
- "Remove social emails"
- "Clear promotional emails"

#### ⭐ Star Emails
- "Star important mails"
- "Mark important emails as starred"
- "Favorite important messages"

#### ✉️ Compose Email
- "Compose a mail to friend@example.com"
- "Send email to john@example.com subject Hello body How are you"
- "Write an email to test@example.com"

### Input Methods

When you run the application, you can choose:
1. **Voice input** - Speak your command into the microphone *(requires Chrome/Edge with Web Speech API)*
2. **Text input** - Type your command manually
3. **Exit** - Quit the application

## 📝 Example Output

```
🎤 Voice-Controlled Email Sorter
Manage your Gmail with voice commands!

✅ Connected to: your.email@gmail.com
✅ All systems ready!

============================================================
Choose input method:
  1. Voice input (microphone)
  2. Text input (keyboard)
  3. Exit

Enter choice (1/2/3): 1

🎙️  Listening... Please speak your command
✅ Heard: "show unread emails"
🧠 Analyzing command: "show unread emails"
📊 Intent: SHOW | Label: UNREAD
📬 Fetching emails...
┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃                    📧 Your Emails                       ┃
┣━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┫
┃ From                      │ Subject                    │ Preview                                    ┃
┣━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┫
┃ John Doe                  │ Meeting Tomorrow          │ Hi, let's schedule a meeting for...        ┃
┃ Jane Smith                │ Project Update            │ Here's the latest update on the...        ┃
┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛
✅ Displayed 2 email(s)
```

## 🔧 Troubleshooting

### Microphone Not Working

- **Windows**: Check microphone permissions in Settings > Privacy > Microphone
- **Linux**: Ensure your user is in the `audio` group: `sudo usermod -a -G audio $USER`
- **macOS**: Check System Preferences > Security & Privacy > Microphone

### PyAudio Installation Issues

**Windows**:
```bash
pip install pipwin
pipwin install pyaudio
```

**Linux**:
```bash
sudo apt-get install portaudio19-dev
pip install pyaudio
```

**macOS**:
```bash
brew install portaudio
pip install pyaudio
```

### OAuth Authentication Errors

- Ensure `credentials.json` is in the project directory
- Check that Gmail API is enabled in Google Cloud Console
- Verify OAuth consent screen is configured
- Delete `token.json` and re-authenticate if token is expired

### Speech Recognition Not Working

- Check internet connection (Google Speech Recognition requires internet)
- Speak clearly and wait for the listening prompt
- Try adjusting microphone volume
- Use text input as a fallback

### Gmail API Errors

- Verify you have granted all required permissions
- Check that your Google account has Gmail enabled
- Ensure you're using the correct OAuth scopes

## 📚 Technical Details

### Architecture

- **main.py**: Entry point, handles voice/text input and orchestrates operations
- **nlp_intent.py**: Natural language processing for intent detection
- **gmail_manager.py**: Gmail API wrapper for email operations

### Intent Detection

The system uses rule-based keyword matching combined with regex patterns to detect:
- **Intent**: show, delete, star, compose
- **Labels**: unread, promotions, social, starred, important
- **Parameters**: email addresses, subjects, body text

### Gmail API Operations

- **List**: Fetches emails with filtering by label/query
- **Delete**: Moves emails to trash
- **Star**: Adds STARRED label to emails
- **Compose**: Creates and sends new emails

## 🔒 Security Notes

- **Never commit** `credentials.json` or `token.json` to version control
- These files contain sensitive OAuth tokens
- Add them to `.gitignore` if using Git
- The `token.json` file is automatically generated and should be kept secure

## 📄 License

This project is provided as-is for educational and demonstration purposes.

## 🤝 Contributing

Feel free to fork, modify, and enhance this project. Some ideas:
- Add more voice commands
- Implement email categorization
- Add support for attachments
- Improve NLP with machine learning models
- Add email templates

## 📞 Support

For issues or questions:
1. Check the Troubleshooting section
2. Verify all dependencies are installed correctly
3. Ensure OAuth credentials are properly configured
4. Review error messages in the console output

---

**Happy Voice-Controlled Email Management! 🎉**

