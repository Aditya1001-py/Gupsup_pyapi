# Drawfix REST API

A modern FastAPI-based REST API service for the Drawfix application, providing mobile app backend services, administrative functionality, and payment processing capabilities.

## 📋 Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Prerequisites](#prerequisites)
- [Installation](#installation)
- [Configuration](#configuration)
- [Development](#development)
- [Testing](#testing)
- [Deployment](#deployment)
- [API Documentation](#api-documentation)
- [Background Tasks](#background-tasks)
- [Contributing](#contributing)

## 🎯 Overview

Drawfix REST API is a comprehensive backend service built with FastAPI that powers the Drawfix mobile application. It provides:

- **Mobile API Endpoints** (v1 & v2) - Core functionality for Android/iOS apps
- **Administrative Dashboard API** - Backend for admin panel operations
- **Payment Processing** - Integrated with Razorpay for secure transactions
- **Background Task Processing** - Using Celery for asynchronous operations
- **Real-time Monitoring** - OpenTelemetry integration for observability

## ✨ Features

- 🚀 **High Performance** - Built with FastAPI for optimal speed
- 🔐 **Secure Authentication** - JWT-based auth with role-based permissions
- 💳 **Payment Integration** - Razorpay payment gateway support
- 📱 **Mobile-First API** - Optimized endpoints for mobile applications
- 🔄 **Background Processing** - Celery workers for async tasks
- 📊 **Observability** - OpenTelemetry tracing and monitoring
- 🐳 **Containerized** - Docker support for easy deployment
- 📖 **Auto-Generated Docs** - Swagger/OpenAPI documentation

## 🛠 Tech Stack

- **Framework**: FastAPI 0.117.1
- **Database**: MongoDB (with Motor async driver)
- **Task Queue**: Celery + Redis/RabbitMQ
- **Authentication**: JWT with python-jose
- **Payment**: Razorpay SDK
- **Caching**: DiskCache
- **Monitoring**: OpenTelemetry
- **Containerization**: Docker
- **Testing**: Pytest

## 📁 Project Structure

```
pyapi/
├── app/
│   ├── api/                 # Mobile API endpoints (v1, v2)
│   ├── admin/              # Admin panel API endpoints
│   ├── celeryapp/          # Celery app and task definitions
│   ├── core/               # Core utilities (config, security, etc.)
│   ├── db/                 # Database configuration and repository
│   ├── dependencies/       # Dependency injection container
│   ├── dtos/               # Data Transfer Objects
│   ├── enums/              # Enumeration definitions
│   ├── helpers/            # Helper utilities (payments, messaging)
│   ├── middlewares/        # Custom middleware
│   ├── models/             # Database models
│   ├── schemas/            # Pydantic schemas
│   └── services/           # Business logic services
├── docs/                   # Documentation and API specs
├── tests/                  # Test suite
├── Dockerfile              # Docker configuration
├── requirements.txt        # Python dependencies
└── README.md              # This file
```

## 📋 Prerequisites

- **Python**: 3.12 or higher
- **Node.js**: For additional tooling (optional)
- **Docker**: For containerized deployment
- **MongoDB**: Database server
- **Redis**: For Celery task queue

## 🚀 Installation

### 1. Clone the Repository

```bash
git clone <repository-url>
cd pyapi
```

### 2. Create Virtual Environment

**Windows (PowerShell):**
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

**macOS/Linux:**
```bash
python -m venv .venv
source .venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Environment Configuration

Create a `.env` file in the root directory with the required environment variables:

```env
# API Configuration
API_WORKERS=1
ENV=development
DEPLOYMENT=fastapi

# Database
MONGODB_URL=mongodb://localhost:27017
DATABASE_NAME=drawfix

# Security
JWT_SECRET_KEY=your-secret-key
JWT_ALGORITHM=HS256

# Payment Gateway
RAZORPAY_KEY_ID=your-razorpay-key-id
RAZORPAY_KEY_SECRET=your-razorpay-secret

# Celery
CELERY_BROKER_URL=redis://localhost:6379/0
CELERY_RESULT_BACKEND=redis://localhost:6379/0

# Other services
BUNNY_CDN_API_KEY=your-bunny-cdn-key
MIXPANEL_TOKEN=your-mixpanel-token
```

## ⚙️ Configuration

The application uses a hierarchical configuration system with the following priority:

1. Environment variables
2. `.env` file
3. Default values in `app/core/config.py`

Key configuration files:
- `config.conf` - Main configuration
- `pytest.ini` - Test configuration

## 💻 Development

### Start the Development Server

```bash
# Using uvicorn directly
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Or using Python module
python -m app.main
```

The API will be available at `http://localhost:8000`

### API Documentation

Once the server is running, access the interactive API documentation:

- **Swagger UI**: `http://localhost:8000/docs`
- **ReDoc**: `http://localhost:8000/redoc`
- **OpenAPI Schema**: `http://localhost:8000/openapi.json`

### Background Tasks (Celery)

Start Celery components for background task processing:

```bash
# Start Celery worker
celery -A app.celeryapp.main worker --loglevel=info

# Start Celery beat (scheduled tasks)
celery -A app.celeryapp.main beat --loglevel=info

# Start Flower (Celery monitoring)
celery -A app.celeryapp.main flower --loglevel=info
```

Access Flower dashboard at `http://localhost:5555`

### Generate Requirements

Update requirements.txt with currently installed packages:

```bash
pip list --not-required --format=freeze > requirements.txt
```

## 🧪 Testing

Run the test suite using pytest:

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=app

# Run specific test file
pytest tests/test_api.py

# Run with verbose output
pytest -v
```

## 🐳 Deployment

### Docker Deployment

#### Development Build

```bash
# Build the image
docker build --no-cache --platform linux/amd64 -t drawfixapis .

# Run the container
docker run -d --env-file .env \
  -e DEPLOYMENT=fastapi \
  -e API_WORKERS=1 \
  -e ENV=server \
  -p 8000:8000 \
  drawfixapis
```

#### Push to Registry

```bash
# Tag for development
docker tag drawfixapis manohardeo/drawfixapis:dev
docker push manohardeo/drawfixapis:dev

# Tag for beta
docker tag drawfixapis manohardeo/drawfixapis:beta
docker push manohardeo/drawfixapis:beta

# Tag for production
docker tag drawfixapis manohardeo/drawfixapis:latest
docker push manohardeo/drawfixapis:latest
```

#### Pull and Run from Registry

```bash
# Development
docker pull manohardeo/drawfixapis:dev
docker run -d --env-file .env \
  -e DEPLOYMENT=fastapi \
  -e API_WORKERS=1 \
  -e ENV=server \
  -p 8000:8000 \
  manohardeo/drawfixapis:dev

# Production
docker pull manohardeo/drawfixapis:latest
docker run -d --env-file .env \
  -e DEPLOYMENT=fastapi \
  -e API_WORKERS=4 \
  -e ENV=production \
  -p 8000:8000 \
  manohardeo/drawfixapis:latest
```

#### Image Retagging

```bash
# Retag existing image with timestamp
docker buildx imagetools create manohardeo/drawfixapis:dev \
  --tag manohardeo/drawfixapis:dev-$(date +%Y%m%d)
```

### Production Deployment

For production deployment, ensure you:

1. **Set appropriate environment variables**
2. **Configure proper logging levels**
3. **Set up load balancing** (nginx/reverse proxy)
4. **Enable HTTPS/TLS**
5. **Configure monitoring and alerting**
6. **Set up database backups**

## 📚 API Documentation

The API is organized into several modules:

### API Endpoints

- **`/v1/`** - Mobile API version 1
- **`/v2/`** - Mobile API version 2  
- **`/admin/v1/`** - Administrative API

### Key Features

- **Authentication**: JWT-based with role permissions
- **Payment Processing**: Razorpay integration for orders and refunds
- **File Management**: Bunny CDN integration for asset management
- **Analytics**: Mixpanel integration for user tracking
- **Localization**: Multi-language support

## ⚡ Background Tasks

The application uses Celery for background task processing:

- **Payment Processing**: Async payment verification
- **Notifications**: Push notification delivery
- **Data Processing**: Large dataset operations
- **Scheduled Tasks**: Periodic maintenance and cleanup

## 🤝 Contributing

1. **Fork the repository**
2. **Create a feature branch**: `git checkout -b feature/amazing-feature`
3. **Commit changes**: `git commit -m 'Add amazing feature'`
4. **Push to branch**: `git push origin feature/amazing-feature`
5. **Create Pull Request**

### Development Guidelines

- Follow PEP 8 style guidelines
- Add tests for new features
- Update documentation as needed
- Ensure all tests pass before submitting PR

## 📝 License

This project is proprietary software. All rights reserved.

## 📞 Support

For support and questions:
- Create an issue in the repository
- Contact the development team
- Check the documentation in the `/docs` folder

---

**Built with ❤️ using FastAPI**

