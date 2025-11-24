Security Scanner Setup Guide

This guide explains how to set up the local LLM environment and run the security assessment script.

Prerequisites

Python 3.8+ installed.

Ollama (or another local inference server like LM Studio/LocalAI) installed.

Step 1: Install Python Dependencies

You need the openai Python library. Even though we aren't using OpenAI's servers, this library is the standard client for interacting with modern local LLM servers.

pip install openai


Step 2: Set up the Local Llama Model

We recommend using Ollama as it is the easiest way to run local models.

Download Ollama: https://ollama.com/

Install & Run Ollama: Follow the installation instructions for your OS.

Pull a Model: Open your terminal and pull a model capable of code analysis (e.g., Llama 3 or CodeLlama).

ollama pull llama3


Note: You can also use mistral, codellama, or qwen2.5-coder.

Verify it's running: Ensure Ollama is running on port 11434. You can usually check this by going to http://localhost:11434/ in your browser (it should say "Ollama is running").

Step 3: Configure the Script

Open security_scanner.py and check the configuration section at the top:

# If you pulled a different model name (e.g. codellama), change this:
MODEL_NAME = "llama3" 

# If you are using LM Studio instead of Ollama, change the URL:
# LOCAL_LLM_URL = "http://localhost:1234/v1"


Step 4: Run the Scanner

You can run the scanner by passing the path to your project directory as an argument.

Example:

python security_scanner.py /path/to/my/project


Output:
The script will print its progress to the console. Once finished, it will generate a file named SECURITY_REPORT.md in the current directory containing the risk assessment.

Notes on Context Window

This script analyzes files one by one. If a single file is extremely large (larger than the model's context window, usually 4k or 8k tokens), the script might truncate it or the model might hallucinate.