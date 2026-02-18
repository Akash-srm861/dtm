# 🚀 Deploy to Render - Complete Guide

Deploy BenefitsFinder to Render in **5 minutes** with their **FREE tier** (no credit card required)!

---

## 🌟 Why Render?

✅ **Forever Free Tier** - 750 hours/month (enough for 24/7 if single app)  
✅ **Automatic HTTPS** - Free SSL certificates  
✅ **GitHub Integration** - Auto-deploy on push  
✅ **Zero Configuration** - Just click and deploy  
✅ **Custom Domains** - Free custom domain support  
✅ **No Credit Card** - Free tier needs no payment info  

⚠️ **Only Downside**: Spins down after 15 min inactivity (30 sec cold start on first request)

---

## 📋 Prerequisites

- ✅ GitHub account with the repository: [Akash-srm861/dtm](https://github.com/Akash-srm861/dtm)
- ✅ Render account (create at [render.com](https://render.com))

---

## 🎯 Step-by-Step Deployment

### Step 1: Create Render Account

1. Go to [render.com](https://render.com)
2. Click **"Get Started for Free"**
3. Sign up with **GitHub** (easiest - auto-connects repos)
4. Authorize Render to access your GitHub repositories

---

### Step 2: Create Web Service

1. Click **"New +"** button (top right)
2. Select **"Web Service"**
3. Choose **"Build and deploy from a Git repository"**
4. Click **"Next"**

---

### Step 3: Connect Repository

1. **Search for your repo**: `Akash-srm861/dtm`
2. Click **"Connect"** button next to it

> **Note**: If you don't see your repo:
> - Click "Configure account" to grant Render access
> - Select the repository and save
> - Refresh the page

---

### Step 4: Configure Service Settings

Fill in the following details:

#### Basic Settings:
```
Name: benefitsfinder
Region: Singapore (or closest to your users)
Branch: main
```

#### Build Settings:
```
Root Directory: (leave empty)
Environment: Python 3
Build Command: pip install -r requirements.txt
Start Command: gunicorn wsgi:app
```

#### Instance Type:
```
Instance Type: Free
```

---

### Step 5: Add Environment Variables

Scroll down to **"Environment Variables"** section and add these:

#### Variable 1:
```
Key: SECRET_KEY
Value: <generate-using-command-below>
```

**Generate SECRET_KEY** (run on your computer):
```bash
# Windows PowerShell
python -c "import secrets; print(secrets.token_hex(32))"

# Linux/Mac Terminal
python3 -c "import secrets; print(secrets.token_hex(32))"
```

Copy the output and paste as the value.

#### Variable 2:
```
Key: FLASK_ENV
Value: production
```

#### Variable 3 (Optional - to disable scheduler and save resources):
```
Key: DISABLE_SCHEDULER
Value: true
```

---

### Step 6: Deploy!

1. Click **"Create Web Service"** at the bottom
2. Render will now:
   - ✅ Clone your repository
   - ✅ Install dependencies (`requirements.txt`)
   - ✅ Start your Flask app with Gunicorn
   - ✅ Assign a free URL: `https://benefitsfinder.onrender.com`

3. **Wait 2-3 minutes** for deployment to complete

4. Look for the message: **"Your service is live 🎉"**

5. Click the URL at the top to open your app!

---

## 🎉 Your App is Now Live!

Your app will be available at:
```
https://benefitsfinder.onrender.com
```

Or your custom URL if you configured one.

---

## 🔧 Post-Deployment Configuration

### Add Custom Domain (Optional)

1. Go to **"Settings"** → **"Custom Domains"**
2. Click **"Add Custom Domain"**
3. Enter your domain (e.g., `schemes.yourdomain.com`)
4. Add the CNAME record to your DNS:
   ```
   CNAME: benefitsfinder.onrender.com
   ```

### Auto-Deploy on Git Push

Render automatically deploys when you push to GitHub:

```bash
# Make changes locally
git add .
git commit -m "Update feature"
git push origin main

# Render automatically detects and deploys!
```

### View Logs

1. Click **"Logs"** tab in Render dashboard
2. See real-time application logs
3. Debug any issues

---

## 📊 Managing Your Deployment

### Check Application Status

- **Dashboard**: [dashboard.render.com](https://dashboard.render.com)
- **Service Page**: Shows deployment status, logs, metrics

### Restart Service

1. Go to service page
2. Click **"Manual Deploy"** → **"Clear build cache & deploy"**

### Update Environment Variables

1. Go to **"Environment"** tab
2. Click **"Add Environment Variable"** or edit existing
3. Click **"Save Changes"**
4. Service will automatically restart

---

## 🐛 Troubleshooting

### Issue: "Build failed"

**Solution**: Check logs for missing dependencies
```bash
# Make sure requirements.txt has all dependencies
pip freeze > requirements.txt
git add requirements.txt
git commit -m "Update dependencies"
git push origin main
```

### Issue: "Application not responding"

**Solution**: Check Start Command
```
Start Command should be: gunicorn wsgi:app
NOT: python app.py
```

### Issue: "Database not found"

**Solution**: The app auto-creates the database on first run. Check logs:
```
# Look for: "Database initialized successfully"
```

If still failing, ensure `database.py` is included in your repo.

### Issue: "Cold starts (30 sec delay)"

**Explanation**: Free tier spins down after 15 minutes of inactivity.

**Solutions**:
1. **Upgrade to Starter plan** ($7/month) - No cold starts
2. **Use a ping service** - Keep app awake:
   - [UptimeRobot](https://uptimerobot.com) (ping every 5 minutes)
   - [Cron-job.org](https://cron-job.org)

### Issue: "Secret key not set"

**Solution**: Add SECRET_KEY environment variable (see Step 5)

---

## 💰 Render Pricing

### Free Tier (Current):
- ✅ 750 hours/month
- ✅ Spins down after 15 min inactivity
- ✅ 512 MB RAM
- ✅ 0.1 CPU
- ✅ Perfect for demo/testing

### Starter Tier ($7/month):
- ✅ Always-on (no cold starts)
- ✅ 512 MB RAM
- ✅ 0.5 CPU
- ✅ Custom domains
- ✅ Better performance

---

## 🔄 Continuous Deployment

Render automatically deploys on every push to `main` branch:

```bash
# Workflow:
1. Make changes locally
2. git commit -m "Your changes"
3. git push origin main
4. Render auto-detects and deploys
5. App updates in 2-3 minutes!
```

---

## 📈 Monitoring

### Built-in Render Metrics:
- **CPU Usage**
- **Memory Usage**
- **Request Count**
- **Response Time**

Access via: Dashboard → Your Service → "Metrics" tab

### Application Health Check:

Your app has a health endpoint:
```
https://benefitsfinder.onrender.com/health
```

Returns:
```json
{
  "status": "healthy",
  "database": "connected",
  "schemes_count": 4579
}
```

---

## 🎯 Performance Tips

### 1. Keep App Awake (Free Tier):

Use UptimeRobot to ping your app every 5 minutes:
```
URL to monitor: https://benefitsfinder.onrender.com/health
Interval: 5 minutes
```

### 2. Optimize Database:

Database is included in repo (4,579 schemes). No additional setup needed!

### 3. Disable Scheduler (if not needed):

Set environment variable:
```
DISABLE_SCHEDULER=true
```

This saves CPU and prevents unnecessary background tasks.

---

## ✅ Deployment Checklist

- [ ] Repository pushed to GitHub
- [ ] Render account created and linked to GitHub
- [ ] Web Service created with correct settings
- [ ] Environment variables added (SECRET_KEY, FLASK_ENV)
- [ ] Deployment successful (service shows "Live")
- [ ] App accessible via Render URL
- [ ] Health check endpoint working (`/health`)
- [ ] Test profile submission and matching
- [ ] Test chatbot functionality
- [ ] (Optional) Custom domain configured
- [ ] (Optional) UptimeRobot monitoring set up

---

## 🎉 That's It!

Your BenefitsFinder app is now **LIVE and PUBLIC**!

Share your URL: `https://benefitsfinder.onrender.com`

---

## 📚 Additional Resources

- **Render Docs**: [render.com/docs](https://render.com/docs)
- **Flask Production Guide**: [flask.palletsprojects.com/deploying](https://flask.palletsprojects.com/deploying/)
- **Gunicorn Docs**: [gunicorn.org](https://gunicorn.org)

---

## 🆘 Need Help?

1. **Check Render Logs**: Dashboard → Service → Logs tab
2. **GitHub Issues**: [Create an issue](https://github.com/Akash-srm861/dtm/issues)
3. **Render Community**: [community.render.com](https://community.render.com)

---

## 🌟 Enjoy Your Deployed App!

**Your Government Scheme Discovery Platform is now helping users worldwide!** 🎊
