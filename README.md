# 🏛️ BenefitsFinder - Government Scheme Discovery Platform

A production-ready Flask web application that helps Indian citizens discover government schemes they're eligible for. Features intelligent matching, AI-powered chatbot assistant, and professional UI.

![Python](https://img.shields.io/badge/Python-3.8+-blue.svg)
![Flask](https://img.shields.io/badge/Flask-3.0+-green.svg)
![License](https://img.shields.io/badge/License-MIT-yellow.svg)

---

## ✨ Features

- **🎯 Smart Matching**: Multi-criteria eligibility matching (age, income, state, category, occupation, gender)
- **🤖 AI Chatbot**: Conversational assistant for scheme discovery with NLP
- **📊 4,579 Schemes**: Comprehensive database of Central and State government benefits
- **🎨 Professional UI**: Modern design with parallax effects and glassmorphism
- **🔍 Smart Filtering**: Dynamic filter system for finding relevant schemes
- **📱 Mobile Responsive**: Optimized for all screen sizes
- **🛡️ Intelligent Fallback**: Handles broken scheme URLs gracefully

---

## 🚀 Quick Start

### Local Development

```bash
# 1. Clone repository
git clone https://github.com/Akash-srm861/dtm.git
cd dtm

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run application
python app.py

# 4. Open browser → http://localhost:5000
```

### Environment Setup

Create `.env` file (optional):

```env
SECRET_KEY=your-secret-key-here
FLASK_ENV=production
```

---

## 📦 Tech Stack

- **Backend**: Flask 3.0+, Python 3.8+
- **Database**: SQLite (4,579 schemes included)
- **Frontend**: HTML5, CSS3, Vanilla JavaScript
- **Deployment**: Gunicorn/Waitress (WSGI servers)
- **AI**: NLP-based chatbot with regex fallbacks

---

## 🌐 Deploy to Render (Easiest - Free Tier!)

### Step-by-Step Guide:

1. **Create Render Account**: [render.com](https://render.com) (Free forever)

2. **New Web Service**:
   - Click **"New +"** → **"Web Service"**
   - Connect your GitHub account
   - Select repository: `Akash-srm861/dtm`

3. **Configure Service**:
   ```
   Name: benefitsfinder
   Environment: Python 3
   Build Command: pip install -r requirements.txt
   Start Command: gunicorn wsgi:app
   ```

4. **Environment Variables** (Add these):
   ```
   SECRET_KEY = <generate-below>
   FLASK_ENV = production
   ```

5. **Generate SECRET_KEY**:
   ```bash
   python -c "import secrets; print(secrets.token_hex(32))"
   ```

6. **Deploy**:
   - Click **"Create Web Service"**
   - Wait 2-3 minutes for deployment
   - Your app will be live at: `https://benefitsfinder.onrender.com`

### Free Tier Limits:
- ✅ 750 hours/month (always-on if only app)
- ✅ Automatic HTTPS
- ✅ Custom domains supported
- ⚠️ Spins down after 15 min inactivity (30sec cold start)

---

## 🌐 Deploy to Heroku (Alternative)

```bash
# 1. Install Heroku CLI & login
heroku login

# 2. Create app
heroku create benefitsfinder

# 3. Set environment variables
python -c "import secrets; print(secrets.token_hex(32))"
heroku config:set SECRET_KEY="<generated-key>"
heroku config:set FLASK_ENV=production

# 4. Deploy
git push heroku main
heroku open
```

---

## 🐳 Deploy with Docker

```bash
# 1. Build image
docker build -t benefitsfinder .

# 2. Run container
docker run -p 5000:5000 \
  -e SECRET_KEY="your-secret-key" \
  -e FLASK_ENV=production \
  benefitsfinder

# 3. Open → http://localhost:5000
```

---

## 🏗️ Project Structure

```
dtm/
├── app.py                      # Flask application & API routes
├── database.py                 # SQLite operations (4,579 schemes)
├── matcher.py                  # Intelligent matching engine
├── chatbot.py                  # AI chatbot with NLP
├── scraper.py                  # Web scraper (optional updates)
├── scheduler.py                # Daily updates (optional)
├── wsgi.py                     # Production WSGI entry
├── requirements.txt            # Python dependencies
├── Procfile                    # Heroku/Render config
├── Dockerfile                  # Docker config
├── runtime.txt                 # Python version
├── benefits.db                 # SQLite database (auto-created)
├── static/
│   ├── style_enhanced.css      # Professional UI (~2,200 lines)
│   └── app.js                  # JavaScript with parallax (~700 lines)
└── templates/
    ├── base.html               # Base with chatbot widget
    ├── index.html              # Profile submission form
    ├── results.html            # Filtered results page
    ├── schemes.html            # Browse all schemes
    ├── scheme_detail.html      # Individual scheme details
    ├── admin.html              # Admin dashboard
    ├── 404.html & 500.html     # Error pages
```

---

## 📦 Module Overview

### `database.py`
- SQLite connection context manager with WAL mode
- Schema: `schemes`, `scheme_rules`, `users`, `scrape_log`
- Full CRUD operations for all tables
- Audit logging for scraping runs

### `scraper.py`
- Rotating User-Agent headers (3 browser profiles)
- Polite request delays (1.5–3.5s random)
- BeautifulSoup HTML parsing with multiple selector fallbacks
- 12 curated seed schemes (PM Kisan, Ayushman Bharat, MUDRA, etc.)
- Scrape audit logging

### `ai_extractor.py`
- `call_llm()` placeholder — swap with OpenAI/Gemini in production
- Regex-based fallback extraction for:
  - Age ranges (handles "18-60", "above 18", "below 35", etc.)
  - Income thresholds (handles ₹ notation, lakh/lac, comma-formatted)
  - Gender detection (female/male/any)
  - Social category (SC, ST, OBC, EWS, BPL, Minority)
  - Occupation (farmer, student, unemployed, self-employed, etc.)
  - State mapping

### `matcher.py`
- Per-field matchers with lenient null handling
- Match scoring (0–6 scale)
- Results sorted by match score (best first)
- `generate_explanation()` — dynamic human-readable eligibility reasons

---

## 🎯 How It Works

1. **User submits profile** (age, state, occupation, income, etc.)
2. **Matching engine** scores schemes based on eligibility criteria
3. **Results ranked** by relevance (occupation +100, state +50, criteria 0-6)
4. **Smart filtering** allows users to refine results
5. **Chatbot assists** with natural language queries

---

## 🤖 Chatbot Commands

Try these in the chatbot:
- "I am a 25 year old student from Delhi"
- "Show me farmer schemes"  
- "What schemes are available in Tamil Nadu?"
- "Tell me about education benefits"
- "I need help with eligibility"

---

## 📊 Database

- **4,579 government schemes** (Central + State)
- **Auto-generated** on first run from included database file
- **Optional daily updates** via scheduler
- File: `benefits.db` (SQLite, ~8MB)

---

## 🔧 Configuration

### Disable Scheduler (saves resources):

In [app.py](app.py):
```python
# Comment out these lines:
# from scheduler import start_scheduler
# start_scheduler()
```

### Custom Port:

```bash
# Linux/Mac
export PORT=8000
python app.py

# Windows PowerShell
$env:PORT=8000
python app.py
```

---

## 🛠️ Development

```bash
# Run in debug mode (auto-reload)
python app.py

# Check database contents
python database.py

# Test matching engine
python matcher.py
```

---

## 📄 License

MIT License - Free to use for any purpose!

---

## 🙏 Acknowledgments

- MyScheme.gov.in for scheme data
- Flask & Python communities
- Open-source contributors

---

## 📧 Contact

**Developer**: Akash  
**GitHub**: [@Akash-srm861](https://github.com/Akash-srm861)  
**Repo**: [dtm](https://github.com/Akash-srm861/dtm)

---

## 🌟 Star this repo if you find it helpful!

---

## 🚀 Live Demo

Deploy your own instance in 5 minutes using Render or Heroku!  
See deployment guides above. ⬆️


### Example API Call

```bash
curl -X POST http://localhost:5000/api/match \
  -H "Content-Type: application/json" \
  -d '{
    "age": 28,
    "income": 150000,
    "gender": "female",
    "state": "Maharashtra",
    "category": "OBC",
    "occupation": "farmer"
  }'
```

---

## 🤖 Integrating a Real LLM

In `ai_extractor.py`, replace the `call_llm()` function body:

```python
# OpenAI example
import openai

def call_llm(prompt: str) -> str:
    client = openai.OpenAI(api_key="your-api-key")
    response = client.chat.completions.create(
        model="gpt-4o",
        messages=[{"role": "user", "content": prompt}]
    )
    return response.choices[0].message.content
```

---

## 📋 Included Government Schemes

| Scheme | State | Max Income |
|--------|-------|-----------|
| PM Kisan Samman Nidhi | Central | ₹1,20,000 |
| PM Awas Yojana (Urban) | Central | ₹18,00,000 |
| Ayushman Bharat PM-JAY | Central | ₹1,00,000 |
| PM Ujjwala Yojana | Central | ₹1,00,000 |
| NSP Post-Matric Scholarship | Central | ₹2,50,000 |
| PM Mudra Yojana | Central | — |
| Sukanya Samriddhi Yojana | Central | — |
| Atal Pension Yojana | Central | — |
| Maharashtra Jan Arogya Yojana | Maharashtra | ₹1,00,000 |
| TN CM Breakfast Scheme | Tamil Nadu | — |
| Rajasthan Palanhar Yojana | Rajasthan | — |
| KALIA Scheme | Odisha | ₹1,00,000 |

---

## 🔧 Configuration

| Setting | Location | Default |
|---------|----------|---------|
| Database path | `database.py` → `DB_PATH` | `benefits.db` |
| Request delay | `scraper.py` → `REQUEST_DELAY_*` | 1.5–3.5s |
| Scheduler time | `app.py` → `start_scheduler()` | 2:00 AM daily |
| Flask secret key | `app.py` → `app.secret_key` | Change in production! |
| Debug mode | `app.py` → `app.run()` | `True` (disable in prod) |
