# Calculations App

A FastAPI web app for creating and managing calculations. Users register, log in, and can browse, read, edit, add and delete (BREAD) their own calculations, through a web interface or a REST API. Data is stored in PostgreSQL.

- **Docker Hub:** https://hub.docker.com/r/badgirljoyjoy/601_module14
- **GitHub Actions:** https://github.com/eaglesandphillypretzels/assignment14/actions

## Run the application

You need [Docker Desktop](https://www.docker.com/products/docker-desktop/).

```bash
git clone https://github.com/eaglesandphillypretzels/assignment14.git
cd assignment14
docker compose up --build
```

| Service | Address |
| --- | --- |
| Web app | http://localhost:8000 |
| API docs (Swagger) | http://localhost:8000/docs |
| pgAdmin | http://localhost:5050 (`admin@example.com` / `admin`) |

Stop it with `Ctrl+C`, then `docker compose down`. The secrets and passwords in `docker-compose.yml` are for local development only.

## API endpoints

Every `/calculations` endpoint needs an `Authorization: Bearer <token>` header. Users can only reach their own calculations; anyone else's return `404`.

| Operation | Request | Success | Errors |
| --- | --- | --- | --- |
| Browse | `GET /calculations` | `200` | `401` |
| Read | `GET /calculations/{id}` | `200` | `400`, `401`, `404` |
| Edit | `PUT /calculations/{id}` | `200` | `400`, `401`, `404`, `422` |
| Add | `POST /calculations` | `201` | `400`, `401`, `422` |
| Delete | `DELETE /calculations/{id}` | `204` | `400`, `401`, `404` |

Accounts use `POST /auth/register` and `POST /auth/login`.

Example body for Add:

```json
{ "type": "division", "inputs": [100, 2, 5] }
```

`type` is `addition`, `subtraction`, `multiplication` or `division`, and `inputs` needs at least two numbers. Edit takes new `inputs` only, because the type of a calculation is fixed once it is created.

## Run the tests

You need Python 3.12 and the database from `docker-compose.yml`.

> **Warning:** the tests delete all tables in the database they use. The commands below use the separate `fastapi_test_db`, so your app data is kept.

```bash
# 1. Start only the database
docker compose up -d db

# 2. Install the dependencies
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
playwright install chromium

# 3. Point the tests at the test database
export DATABASE_URL=postgresql://postgres:postgres@localhost:5432/fastapi_test_db
# Windows PowerShell: $env:DATABASE_URL="postgresql://postgres:postgres@localhost:5432/fastapi_test_db"

# 4. Run everything
pytest
```

Run one group at a time:

```bash
pytest tests/unit/ tests/integration/ --cov=app --cov-fail-under=90   # fails below 90% coverage
pytest tests/e2e/ --no-cov                                            # Playwright browser tests
```

The E2E tests start the app themselves. An HTML coverage report is written to `htmlcov/index.html`.

## CI/CD

`.github/workflows/test.yml` runs on every push and pull request to `main`:

1. **test:** unit and integration tests (at least 90% coverage), then the Playwright tests
2. **security:** Trivy scan of the Docker image, which fails on critical or high vulnerabilities that have a fix
3. **deploy:** builds the image and pushes it to Docker Hub (`main` only)

The deploy job needs two repository secrets: `DOCKERHUB_USERNAME` and `DOCKERHUB_TOKEN`.


# 📦 Project Setup

---

# 🧩 1. Install Homebrew (Mac Only)

> Skip this step if you're on Windows.

Homebrew is a package manager for macOS.  
You’ll use it to easily install Git, Python, Docker, etc.

**Install Homebrew:**

```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
```

**Verify Homebrew:**

```bash
brew --version
```

If you see a version number, you're good to go.

---

# 🧩 2. Install and Configure Git

## Install Git

- **MacOS (using Homebrew)**

```bash
brew install git
```

- **Windows**

Download and install [Git for Windows](https://git-scm.com/download/win).  
Accept the default options during installation.

**Verify Git:**

```bash
git --version
```

---

## Configure Git Globals

Set your name and email so Git tracks your commits properly:

```bash
git config --global user.name "Your Name"
git config --global user.email "your_email@example.com"
```

Confirm the settings:

```bash
git config --list
```

---

## Generate SSH Keys and Connect to GitHub

> Only do this once per machine.

1. Generate a new SSH key:

```bash
ssh-keygen -t ed25519 -C "your_email@example.com"
```

(Press Enter at all prompts.)

2. Start the SSH agent:

```bash
eval "$(ssh-agent -s)"
```

3. Add the SSH private key to the agent:

```bash
ssh-add ~/.ssh/id_ed25519
```

4. Copy your SSH public key:

- **Mac/Linux:**

```bash
cat ~/.ssh/id_ed25519.pub | pbcopy
```

- **Windows (Git Bash):**

```bash
cat ~/.ssh/id_ed25519.pub | clip
```

5. Add the key to your GitHub account:
   - Go to [GitHub SSH Settings](https://github.com/settings/keys)
   - Click **New SSH Key**, paste the key, save.

6. Test the connection:

```bash
ssh -T git@github.com
```

You should see a success message.

---

# 🧩 3. Clone the Repository

Now you can safely clone the course project:

```bash
git clone <repository-url>
cd <repository-directory>
```

---

# 🛠️ 4. Install Python 3.10+

## Install Python

- **MacOS (Homebrew)**

```bash
brew install python
```

- **Windows**

Download and install [Python for Windows](https://www.python.org/downloads/).  
✅ Make sure you **check the box** `Add Python to PATH` during setup.

**Verify Python:**

```bash
python3 --version
```
or
```bash
python --version
```

---

## Create and Activate a Virtual Environment

(Optional but recommended)

```bash
python3 -m venv venv
source venv/bin/activate   # Mac/Linux
venv\Scripts\activate.bat  # Windows
```

### Install Required Packages

```bash
pip install -r requirements.txt
```

---

# 🐳 5. (Optional) Docker Setup

> Skip if Docker isn't used in this module.

## Install Docker

- [Install Docker Desktop for Mac](https://www.docker.com/products/docker-desktop/)
- [Install Docker Desktop for Windows](https://www.docker.com/products/docker-desktop/)

## Build Docker Image

```bash
docker build -t <image-name> .
```

## Run Docker Container

```bash
docker run -it --rm <image-name>
```

---

# 🚀 6. Running the Project

- **Without Docker**:

```bash
python main.py
```

(or update this if the main script is different.)

- **With Docker**:

```bash
docker run -it --rm <image-name>
```

---

# 📝 7. Submission Instructions

After finishing your work:

```bash
git add .
git commit -m "Complete Module X"
git push origin main
```

Then submit the GitHub repository link as instructed.

---

# 🔥 Useful Commands Cheat Sheet

| Action                         | Command                                          |
| ------------------------------- | ------------------------------------------------ |
| Install Homebrew (Mac)          | `/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"` |
| Install Git                     | `brew install git` or Git for Windows installer |
| Configure Git Global Username  | `git config --global user.name "Your Name"`      |
| Configure Git Global Email     | `git config --global user.email "you@example.com"` |
| Clone Repository                | `git clone <repo-url>`                          |
| Create Virtual Environment     | `python3 -m venv venv`                           |
| Activate Virtual Environment   | `source venv/bin/activate` / `venv\Scripts\activate.bat` |
| Install Python Packages        | `pip install -r requirements.txt`               |
| Build Docker Image              | `docker build -t <image-name> .`                |
| Run Docker Container            | `docker run -it --rm <image-name>`               |
| Push Code to GitHub             | `git add . && git commit -m "message" && git push` |

---

# 📋 Notes

- Install **Homebrew** first on Mac.
- Install and configure **Git** and **SSH** before cloning.
- Use **Python 3.10+** and **virtual environments** for Python projects.
- **Docker** is optional depending on the project.

---

# 📎 Quick Links

- [Homebrew](https://brew.sh/)
- [Git Downloads](https://git-scm.com/downloads)
- [Python Downloads](https://www.python.org/downloads/)
- [Docker Desktop](https://www.docker.com/products/docker-desktop/)
- [GitHub SSH Setup Guide](https://docs.github.com/en/authentication/connecting-to-github-with-ssh)
