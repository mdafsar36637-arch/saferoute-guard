"""
Gemini AI Service - Contextual safety analysis and route explanations
using Google Gemini API.
"""

import httpx
import json
from typing import Optional
from app.config import get_settings

settings = get_settings()

GEMINI_API_URL = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent"


class GeminiService:
    """Interface to Google Gemini API for contextual AI analysis."""

    def __init__(self):
        self.api_key = settings.GEMINI_API_KEY

    async def analyze_route_safety(self, route_data: dict) -> str:
        """Generate AI-powered route safety summary."""
        prompt = f"""You are a safety navigation AI assistant. Analyze this route data and provide a brief, actionable safety summary in 2-3 sentences.

Route Data:
- Route Type: {route_data.get('route_type', 'N/A')}
- Distance: {route_data.get('distance_km', 'N/A')} km
- Duration: {route_data.get('duration_minutes', 'N/A')} minutes
- Safety Score: {route_data.get('safety_score', 'N/A')}/100
- Crime Risk Score: {route_data.get('crime_risk_score', 'N/A')}/100
- Lighting Score: {route_data.get('lighting_score', 'N/A')}/100
- Risk Factors: {json.dumps(route_data.get('risk_factors', []))}

Provide a concise safety assessment and any specific recommendations."""

        return await self._generate(prompt)

    async def analyze_emergency(self, sos_data: dict) -> dict:
        """Generate AI analysis for an emergency situation."""
        prompt = f"""You are an emergency response AI. Analyze this SOS alert and provide structured response guidance.

Emergency Data:
- Type: {sos_data.get('emergency_type', 'general')}
- Threat Level: {sos_data.get('threat_level', 'N/A')}/100
- Time: {sos_data.get('time', 'N/A')}
- Police ETA: {sos_data.get('police_eta', 'N/A')} minutes
- Hospital ETA: {sos_data.get('hospital_eta', 'N/A')} minutes
- Location Safety Score: {sos_data.get('safety_score', 'N/A')}/100

Respond in JSON format with keys: "urgency_level", "immediate_actions" (list of 3 steps), "safety_tips" (list of 2 tips), "summary" (one sentence)."""

        response = await self._generate(prompt)
        try:
            # Try to parse as JSON
            cleaned = response.strip()
            if cleaned.startswith("```json"):
                cleaned = cleaned[7:]
            if cleaned.startswith("```"):
                cleaned = cleaned[3:]
            if cleaned.endswith("```"):
                cleaned = cleaned[:-3]
            return json.loads(cleaned.strip())
        except (json.JSONDecodeError, Exception):
            return {
                "urgency_level": "high",
                "immediate_actions": [
                    "Stay calm and find a safe location",
                    "Keep your phone charged and accessible",
                    "Wait for emergency responders",
                ],
                "safety_tips": [
                    "Stay in a well-lit, populated area",
                    "Share your live location with trusted contacts",
                ],
                "summary": response[:200] if response else "Emergency response in progress.",
            }

    async def generate_safety_recommendations(
        self, safety_score: dict, safety_mode: str = "default"
    ) -> list[str]:
        """Generate contextual safety recommendations based on area analysis."""
        prompt = f"""As a public safety AI, provide 3 specific, actionable safety recommendations for a traveler based on this area analysis.

Safety Mode: {safety_mode}
Overall Safety Score: {safety_score.get('overall_score', 50)}/100
Risk Level: {safety_score.get('risk_level', 'moderate')}
Crime Score: {safety_score.get('crime_score', 50)}/100
Lighting Score: {safety_score.get('lighting_score', 50)}/100
Risk Factors: {json.dumps(safety_score.get('risk_factors', []))}

Return exactly 3 recommendations as a JSON array of strings. Be specific and practical."""

        response = await self._generate(prompt)
        try:
            cleaned = response.strip()
            if cleaned.startswith("```json"):
                cleaned = cleaned[7:]
            if cleaned.startswith("```"):
                cleaned = cleaned[3:]
            if cleaned.endswith("```"):
                cleaned = cleaned[:-3]
            result = json.loads(cleaned.strip())
            if isinstance(result, list):
                return result[:3]
        except Exception:
            pass
        return safety_score.get("recommendations", [
            "Stay aware of your surroundings",
            "Share your location with trusted contacts",
            "Stick to well-lit main roads when possible",
        ])

    async def _generate(self, prompt: str) -> str:
        """Send prompt to Gemini API and return response text."""
        if not self.api_key:
            return "AI analysis unavailable - API key not configured."

        url = f"{GEMINI_API_URL}?key={self.api_key}"
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.4,
                "maxOutputTokens": 500,
            },
        }

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(url, json=payload)
                if resp.status_code == 200:
                    data = resp.json()
                    candidates = data.get("candidates", [])
                    if candidates:
                        parts = candidates[0].get("content", {}).get("parts", [])
                        if parts:
                            return parts[0].get("text", "")
                return "AI analysis currently unavailable."
        except Exception as e:
            return f"AI analysis error: {str(e)}"
