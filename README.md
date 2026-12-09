# TrustCheck

**Evidence-Based Internship & Job Offer Verification Platform**

A full-stack application that helps students and job seekers assess recruitment emails, recruiters, companies, offer letters, and websites using evidence-based checks.

[Open TrustCheck](https://frontend-henna-delta-35.vercel.app) · [API health](https://trustcheck-api-production.up.railway.app/health) · [Deployment guide](DEPLOYMENT.md)

## What TrustCheck checks

| Check | Evidence reviewed |
| --- | --- |
| Email | Sender and Reply-To domains, differences from the official company domain, linked domains and misleading link text, reported SPF, DKIM, and DMARC results, requests for money or sensitive information, and urgent language |
| Company and website | Domain registration data, DNS, HTTPS, and website content |
| Recruiter | Mail and authentication records for the domain in the recruiter’s address |
| Offer letter | Details extracted from a PDF, including the company, contact information, role, and salary when available |

For an email check, paste the message and sender address or upload the original `.eml` file (up to 1 MB). Add the official company domain if you know it. An original file can include authentication results reported by the receiving mail system. TrustCheck surfaces those results for review and gives an assessment of **Suspicious**, **Insufficient evidence**, or **No clear red flags found**. Use the findings to help decide what to confirm through the company’s official channels.

## Architecture

- **Frontend**: Next.js 15 + TypeScript + Tailwind CSS + shadcn/ui
- **Backend**: FastAPI + Python 3.12 + SQLAlchemy
- **Database**: PostgreSQL on Supabase
- **Production hosting**: Vercel for the frontend and Railway for the API

## Project Structure

```
trustcheck/
├── frontend/              # Next.js application
│   ├── src/
│   │   ├── app/          # Next.js App Router
│   │   ├── components/   # React components
│   │   ├── lib/         # Utilities
│   │   ├── hooks/       # Custom hooks
│   │   └── types/       # TypeScript types
│   └── package.json
├── backend/              # FastAPI application
│   ├── app/
│   │   ├── api/         # API routes
│   │   ├── services/    # Business logic
│   │   ├── repositories/# Data access
│   │   ├── models/      # SQLAlchemy models
│   │   ├── schemas/     # Pydantic schemas
│   │   ├── core/        # Config, security, logging
│   │   └── utils/       # Helpers
│   ├── alembic/         # Database migrations
│   └── main.py          # Entry point
├── uploads/             # File storage
└── docs/               # Documentation
```

## Quick Start

### Prerequisites

- Node.js 20+
- Python 3.12+
- PostgreSQL 15+

### Backend Setup

```bash
cd backend
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env with your database credentials
alembic upgrade head
python main.py
```

### Frontend Setup

```bash
cd frontend
npm install
cp .env.local.example .env.local
# Edit .env.local with API URL
npm run dev
```

## Environment Variables

See the [frontend environment template](frontend/.env.local.example) and [backend environment template](backend/.env.example).

## License

MIT
