# Pangu

Pangu ("share" in Malayalam) splits shared bills. Make a group, add who paid for what, and it shows who should pay whom.

## How it works

| Part | Made with | Job |
|---|---|---|
| Frontend | React, served by nginx | The pages people use. nginx passes `/api` requests to the backend. |
| Backend | Python Flask, run by Gunicorn | Saves expenses and works out the payments. |
| Database | SQLite in a Docker volume | Keeps groups and expenses between deployments. |

Money is stored in paise as whole numbers, so ₹100 split between 3 people never loses a paisa.

There are no accounts. Each group has a long random link, and anyone with the link can see and edit the group.

## Run it on your computer

With Docker:

    docker compose up --build

Then open http://localhost.

Run the backend tests:

    cd backend
    pip install -r requirements-dev.txt
    pytest -v

## CI/CD

Every push to `main` starts `.github/workflows/ci-cd.yml`:

1. **Build and test:** runs the backend tests and builds the frontend.
2. **Create and push Docker images:** builds both images and stores them in GitHub Container Registry.
3. **Deploy to AWS EC2:** starts the new images on the server and checks that the live site answers.

If a job fails, the ones after it don't run.

The workflow needs two repository secrets: `EC2_HOST` (the server's IP address) and `EC2_SSH_KEY` (the private key).
