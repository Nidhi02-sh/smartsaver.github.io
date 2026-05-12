# SmartSaver

SmartSaver is a Flask + SQLite personal finance dashboard based on the supplied synopsis. It includes secure login, income and expense tracking, budget alerts, savings goals, bill reminders, analytics charts, and configurable UPI payment links.

## How to Run

1. Install Python 3.10 or newer from https://www.python.org/downloads/ and tick **Add Python to PATH** during installation.
2. Easiest option: double-click `start_smartsaver.bat`. It installs the required packages and starts the app.

Manual option:

1. Open PowerShell in this folder:

   ```powershell
   cd "D:\capstpone project"
   ```

2. Create and activate a virtual environment:

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

   If `py` is not available, use:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

3. Install dependencies:

   ```powershell
   pip install -r requirements.txt
   ```

4. Start the application:

   ```powershell
   flask --app app run --debug
   ```

5. Open the app in your browser:

   ```text
   http://127.0.0.1:5000
   ```

## UPI Payment Setup

After registering and logging in, open **UPI Settings** from the sidebar and enter your real UPI ID, for example:

```text
yourname@oksbi
yourname@okicici
9876543210@ybl
```

SmartSaver then creates browser payment pages for bill payments and savings goal contributions. Each payment page contains a real `upi://pay` link and a QR code.

If you are using the app on a laptop or desktop, scan the QR code with any UPI app on your phone. Direct `upi://pay` links usually work only on mobile browsers where a UPI app is installed.

## Main Features

- User registration and login with hashed passwords
- Dashboard summary for income, expenses, balance, and savings rate
- Income and expense CRUD-style entry
- Category-wise expense charts and monthly trend charts
- Budget planner with live usage warnings
- Savings goals with progress tracking and UPI contribution links
- Bill reminders with due-date status and UPI payment links
- Responsive UI for desktop and mobile screens
