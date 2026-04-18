"""
Voice-Controlled Email Sorter
Main entry point that captures voice input, processes it, and executes Gmail operations.
"""

import speech_recognition as sr
import pyttsx3
import sys
from rich.console import Console
from rich.panel import Panel
from rich.text import Text
from gmail_manager import GmailManager
from nlp_intent import IntentDetector

console = Console()

# Initialize text-to-speech engine (optional)
try:
    tts_engine = pyttsx3.init()
    tts_engine.setProperty('rate', 150)  # Speech rate
    tts_enabled = True
except:
    tts_enabled = False
    console.print("[yellow]⚠️  Text-to-speech not available. Continuing without voice output.[/yellow]")


def speak(text: str):
    """Convert text to speech (if enabled)."""
    if tts_enabled:
        try:
            tts_engine.say(text)
            tts_engine.runAndWait()
        except:
            pass


def listen_to_voice() -> str:
    """
    Capture voice input from microphone and convert to text.
    
    Returns:
        Transcribed text string, or None if error
    """
    recognizer = sr.Recognizer()
    microphone = sr.Microphone()
    
    try:
        console.print(Panel.fit(
            "[bold cyan]🎙️  Listening... Please speak your command[/bold cyan]",
            border_style="cyan"
        ))
        
        with microphone as source:
            # Adjust for ambient noise
            recognizer.adjust_for_ambient_noise(source, duration=0.5)
            
            # Listen for audio
            audio = recognizer.listen(source, timeout=5, phrase_time_limit=10)
        
        console.print("[cyan]🔄 Processing speech...[/cyan]")
        
        # Recognize speech using Google Speech Recognition
        try:
            text = recognizer.recognize_google(audio)
            console.print(f"[green]✅ Heard: \"{text}\"[/green]")
            return text
        except sr.UnknownValueError:
            console.print("[red]❌ Could not understand audio. Please try again.[/red]")
            return None
        except sr.RequestError as e:
            console.print(f"[red]❌ Speech recognition service error: {e}[/red]")
            return None
            
    except sr.WaitTimeoutError:
        console.print("[yellow]⏱️  No speech detected. Please try again.[/yellow]")
        return None
    except Exception as e:
        console.print(f"[red]❌ Error capturing audio: {e}[/red]")
        return None


def get_text_input() -> str:
    """
    Get text input from user (fallback if voice fails).
    
    Returns:
        User input text
    """
    console.print(Panel.fit(
        "[bold cyan]⌨️  Type your command:[/bold cyan]",
        border_style="cyan"
    ))
    return input("> ").strip()


def execute_command(intent_result: dict, gmail: GmailManager):
    """
    Execute Gmail operation based on detected intent.
    
    Args:
        intent_result: Dictionary with intent and parameters
        gmail: GmailManager instance
    """
    intent = intent_result.get('intent')
    
    if not intent:
        console.print("[red]❌ Could not detect intent. Please try again.[/red]")
        speak("I couldn't understand your command. Please try again.")
        return
    
    console.print(f"[cyan]🔍 Detected Intent: {intent.upper()}[/cyan]")
    
    try:
        if intent == 'show':
            # Show emails
            label = intent_result.get('label', '')
            query = intent_result.get('query', '')
            
            emails = gmail.list_emails(query=query, label=label, max_results=10)
            gmail.display_emails(emails)
            
            if emails:
                speak(f"Found {len(emails)} emails")
            else:
                speak("No emails found")
        
        elif intent == 'delete':
            # Delete emails
            label = intent_result.get('label', '')
            query = intent_result.get('query', '')
            
            # Safety confirmation for delete operations
            console.print("[yellow]⚠️  This will permanently delete emails. Proceeding...[/yellow]")
            
            deleted_count = gmail.delete_emails(query=query, label=label)
            
            if deleted_count > 0:
                speak(f"Deleted {deleted_count} emails")
            else:
                speak("No emails were deleted")
        
        elif intent == 'star':
            # Star emails
            label = intent_result.get('label', '')
            query = intent_result.get('query', '')
            
            starred_count = gmail.star_emails(query=query, label=label)
            
            if starred_count > 0:
                speak(f"Starred {starred_count} emails")
            else:
                speak("No emails were starred")
        
        elif intent == 'compose':
            # Compose and send email
            to_email = intent_result.get('to_email')
            subject = intent_result.get('subject', 'No Subject')
            body = intent_result.get('body', '')
            
            # If email not detected, prompt for it
            if not to_email:
                console.print("[yellow]📧 Recipient email not detected. Please provide it:[/yellow]")
                to_email = input("To: ").strip()
            
            # If subject not detected, prompt for it
            if not subject or subject == '':
                console.print("[yellow]📝 Subject not detected. Please provide it:[/yellow]")
                subject = input("Subject: ").strip() or 'No Subject'
            
            # If body not detected, prompt for it
            if not body or body == '':
                console.print("[yellow]💬 Email body not detected. Please provide it:[/yellow]")
                body = input("Body: ").strip()
            
            if to_email and body:
                success = gmail.compose_email(to_email, subject, body)
                if success:
                    speak("Email sent successfully")
                else:
                    speak("Failed to send email")
            else:
                console.print("[red]❌ Missing required information (to_email or body)[/red]")
                speak("Missing required information to send email")
        
        else:
            console.print(f"[red]❌ Unknown intent: {intent}[/red]")
            speak("I don't know how to handle that command")
    
    except Exception as e:
        console.print(f"[red]❌ Error executing command: {e}[/red]")
        speak("An error occurred while processing your request")


def main():
    """Main application loop."""
    # Display welcome banner
    welcome_text = Text()
    welcome_text.append("🎤 Voice-Controlled Email Sorter\n", style="bold cyan")
    welcome_text.append("Manage your Gmail with voice commands!\n\n", style="dim")
    welcome_text.append("Example commands:\n", style="bold")
    welcome_text.append("  • 'Show unread emails'\n", style="yellow")
    welcome_text.append("  • 'Delete all promotional mails'\n", style="yellow")
    welcome_text.append("  • 'Star important mails'\n", style="yellow")
    welcome_text.append("  • 'Compose a mail to friend@example.com'\n", style="yellow")
    
    console.print(Panel(welcome_text, border_style="cyan", title="Welcome"))
    
    # Initialize components
    try:
        console.print("[cyan]🔧 Initializing components...[/cyan]")
        gmail = GmailManager()
        intent_detector = IntentDetector()
        
        # Get user's email address
        user_email = gmail.get_email_address()
        if user_email:
            console.print(f"[green]✅ Connected to: {user_email}[/green]")
        
        console.print("[green]✅ All systems ready![/green]\n")
        
    except Exception as e:
        console.print(f"[red]❌ Initialization failed: {e}[/red]")
        console.print("[yellow]Please check your credentials.json file and try again.[/yellow]")
        sys.exit(1)
    
    # Main loop
    while True:
        try:
            console.print("\n" + "="*60)
            console.print("[bold cyan]Choose input method:[/bold cyan]")
            console.print("  1. Voice input (microphone)")
            console.print("  2. Text input (keyboard)")
            console.print("  3. Exit")
            
            choice = input("\nEnter choice (1/2/3): ").strip()
            
            if choice == '3':
                console.print("[cyan]👋 Goodbye![/cyan]")
                speak("Goodbye!")
                break
            
            # Get user input
            if choice == '1':
                user_text = listen_to_voice()
            elif choice == '2':
                user_text = get_text_input()
            else:
                console.print("[yellow]⚠️  Invalid choice. Please try again.[/yellow]")
                continue
            
            if not user_text:
                continue
            
            # Detect intent
            console.print(f"[cyan]🧠 Analyzing command: \"{user_text}\"[/cyan]")
            intent_result = intent_detector.detect_intent(user_text)
            
            # Display detected intent
            console.print(f"[green]📊 {intent_detector.format_intent_result(intent_result)}[/green]")
            
            # Execute command
            execute_command(intent_result, gmail)
            
        except KeyboardInterrupt:
            console.print("\n[yellow]⚠️  Interrupted by user[/yellow]")
            break
        except Exception as e:
            console.print(f"[red]❌ Unexpected error: {e}[/red]")
            import traceback
            console.print(f"[dim]{traceback.format_exc()}[/dim]")


if __name__ == "__main__":
    main()

