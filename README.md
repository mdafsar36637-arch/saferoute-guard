# 🛡️ SafeRoute Guardian AI

> **Navigate Safely, Not Just Quickly**

SafeRoute Guardian AI is an AI-powered safety navigation and emergency response platform that helps citizens travel safely by considering real-world risks that traditional navigation systems ignore.

Unlike conventional navigation apps that focus only on speed and distance, SafeRoute Guardian AI analyzes crime hotspots, accident-prone roads, construction zones, flood risks, and environmental hazards to recommend the safest possible route.

---

## 📌 Problem Statement

Current navigation applications optimize routes based on distance and travel time.

However, they fail to consider:

- Crime-prone areas
- Accident hotspots
- Construction zones
- Poorly lit streets
- Flood-prone roads
- Emergency situations

This can expose users to unnecessary risks, especially women, senior citizens, and late-night travelers.

---

## 💡 Solution

SafeRoute Guardian AI introduces safety-aware navigation combined with an intelligent emergency response system.

The platform continuously evaluates route risks and recommends safer alternatives based on user preferences and environmental conditions.

---

## 🚀 Key Features

### 🗺️ Safe Route Navigation

Generate:

- Fastest Route
- Shortest Route
- Safest Route

The safest route minimizes risk while maintaining practical travel time.

### 👩 Women Safety Mode

- Well-lit roads
- Busy streets
- Lower-crime areas
- Main roads over isolated shortcuts

### 🌙 Night Safety Mode

- Avoids isolated roads
- Avoids poorly illuminated streets
- Avoids high-risk neighborhoods

### 👴 Senior Citizen Mode

- Avoids construction areas
- Avoids hazardous crossings
- Avoids accident-prone roads
- Avoids unsafe pedestrian routes

### 🌧️ Rain & Flood Mode

- Avoids waterlogged roads
- Avoids flood-prone zones
- Avoids low-lying areas

### 🚨 Smart SOS Emergency System

One-tap emergency activation:

- Live GPS sharing
- Emergency alerts
- Route sharing
- Continuous location updates
- Emergency contact notifications

### 👮 Police Assistance Integration

Automatically:

- Finds nearest police station
- Finds nearest patrol unit
- Shares victim location
- Calculates response route
- Displays estimated response time

### 👨‍👩‍👧 Guardian Circle

Users can add trusted contacts:

- Parents
- Family Members
- Friends

SOS alerts automatically notify guardians.

### 🤖 AI Safety Risk Engine

Analyzes:

- Crime Risk
- Accident Risk
- Construction Risk
- Flood Risk
- Environmental Risk

Generates a dynamic Safety Score for route optimization.

---

## 🏗️ System Architecture

```text
User
 ↓
Frontend
 ↓
Backend API
 ↓
AI Risk Engine
 ↓
Maps & Routing Services
 ↓
Safety Recommendations

Emergency Events:
User → SOS → Guardian Circle + Police Assistance System
```

---

## 🛠️ Tech Stack

### Frontend

- React.js
- Tailwind CSS
- Leaflet.js

### Backend

- FastAPI
- Python

### Database

- PostgreSQL
- PostGIS

### AI Layer

- Gemini API
- Scikit-learn

### Maps & Navigation

- OpenStreetMap
- OpenRouteService API

### Notifications

- Firebase Cloud Messaging

### Deployment

- Vercel
- Render

---

## 📂 Project Structure

```text
SafeRoute-Guardian-AI/
│
├── frontend/
│   ├── components/
│   ├── pages/
│   └── assets/
│
├── backend/
│   ├── api/
│   ├── models/
│   ├── services/
│   └── database/
│
├── ai-engine/
│   ├── risk_scoring/
│   ├── route_analysis/
│   └── prediction_models/
│
├── docs/
│   ├── README.md
│   ├── USER_MANUAL.md
│   └── CONTRIBUTING.md
│
└── requirements.txt
```

---

## ⚙️ Installation

### Clone Repository

```bash
git clone https://github.com/your-username/SafeRoute-Guardian-AI.git
```

### Navigate to Project

```bash
cd SafeRoute-Guardian-AI
```

### Install Backend Dependencies

```bash
pip install -r requirements.txt
```

### Start Backend

```bash
uvicorn main:app --reload
```

### Start Frontend

```bash
npm install
npm run dev
```

---

## 🎯 Expected Impact

### For Citizens

- Safer travel experience
- Reduced exposure to dangerous areas
- Faster emergency assistance

### For Authorities

- Better emergency coordination
- Improved response efficiency
- Real-time incident awareness

### For Smart Cities

- Data-driven safety planning
- Better urban infrastructure management
- Improved public safety monitoring

---

## 👥 Team SKY

| Name | Role |
|--------|--------|
| Shreyas Singireddy | Team Lead & Project Management |
| Karthik | Frontend & UI/UX Development |
| Yashwanth | Backend Development & API Integration |
| Afsar | AI/ML & Safety Risk Intelligence |
| Mani Teja | Maps Integration & Emergency Systems |

---

## 🔮 Future Enhancements

- Real-time crime data integration
- Voice-enabled SOS activation
- AI-powered threat prediction
- Smart wearable integration
- Government emergency service integration
- Crowd-sourced safety reporting

---

## 📄 License

This project was developed as part of a Civic Tech Hackathon initiative focused on improving public safety through intelligent navigation systems.

---

## ⭐ Project Motto

**"Navigate Safely, Not Just Quickly."**