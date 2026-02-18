"""
chatbot.py
----------
Intelligent chatbot agent for BenefitsFinder.
Helps users find schemes and answer questions about eligibility.
"""

import re
from matcher import match_schemes
from database import get_all_schemes
import sqlite3


class BenefitsBot:
    """AI Agent to help users discover government schemes"""
    
    def __init__(self):
        self.conversation_context = {}
        
    def process_message(self, message: str, session_id: str = "default") -> dict:
        """
        Process user message and return appropriate response
        
        Returns:
            {
                'response': str,
                'suggestions': list[str],
                'schemes': list[dict] (optional)
            }
        """
        message_lower = message.lower().strip()
        
        # Initialize context for session
        if session_id not in self.conversation_context:
            self.conversation_context[session_id] = {}
        
        # Greeting
        if any(word in message_lower for word in ['hi', 'hello', 'hey', 'start']):
            return self._greeting()
        
        # Help request
        if any(word in message_lower for word in ['help', 'how', 'what can you do']):
            return self._help_message()
        
        # Scheme search by name
        if 'find scheme' in message_lower or 'search scheme' in message_lower:
            return self._search_schemes(message)
        
        # Category questions
        if 'category' in message_lower or 'sc' in message_lower or 'st' in message_lower or 'obc' in message_lower:
            return self._explain_categories()
        
        # State questions
        if 'which state' in message_lower or 'states' in message_lower:
            return self._list_states()
        
        # Occupation questions
        if 'occupation' in message_lower or 'job' in message_lower or 'student' in message_lower or 'farmer' in message_lower:
            return self._explain_occupations()
        
        # Income questions
        if 'income' in message_lower or 'salary' in message_lower or 'earning' in message_lower:
            return self._explain_income()
        
        # Count schemes
        if 'how many' in message_lower or 'total schemes' in message_lower:
            return self._count_schemes()
        
        # Eligibility check with extracted info
        if any(word in message_lower for word in ['am i eligible', 'can i get', 'qualify', 'match']):
            return self._check_eligibility(message, session_id)
        
        # Default: Smart response
        return self._smart_response(message)
    
    def _greeting(self) -> dict:
        return {
            'response': "👋 Hello! I'm your BenefitsFinder assistant. I can help you discover government schemes you're eligible for!\n\nI can help you with:\n• Finding schemes based on your profile\n• Explaining eligibility criteria\n• Searching for specific schemes\n• Answering questions about categories, states, and occupations\n\nWhat would you like to know?",
            'suggestions': [
                'Find schemes for me',
                'How many schemes are available?',
                'What categories exist?',
                'Explain eligibility'
            ]
        }
    
    def _help_message(self) -> dict:
        return {
            'response': "🤖 Here's what I can help you with:\n\n📋 **Find Schemes**: Tell me your age, state, occupation, and I'll find matching schemes\n\n🔍 **Search**: Search for specific scheme names\n\n📊 **Statistics**: Ask about total schemes, states covered, etc.\n\n❓ **Explain**: Ask about categories (SC/ST/OBC), occupations, income limits\n\n💡 **Check Eligibility**: Ask 'Am I eligible for [scheme name]?'\n\nTry asking me something!",
            'suggestions': [
                'I am 25 years old student from Delhi',
                'Find schemes for farmers',
                'What is SC category?',
                'How many schemes in Tamil Nadu?'
            ]
        }
    
    def _search_schemes(self, message: str) -> dict:
        # Extract scheme name from message
        match = re.search(r'find scheme[s]?\s+(.+)', message.lower())
        if match:
            search_term = match.group(1).strip()
            
            conn = sqlite3.connect('benefits.db')
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT name, description, state
                FROM schemes
                WHERE LOWER(name) LIKE ?
                LIMIT 5
            """, (f'%{search_term}%',))
            
            results = cursor.fetchall()
            conn.close()
            
            if results:
                response = f"🔍 Found {len(results)} schemes matching '{search_term}':\n\n"
                for name, desc, state in results:
                    response += f"• **{name}**\n"
                    response += f"  State: {state}\n"
                    if desc:
                        response += f"  {desc[:100]}...\n"
                    response += "\n"
                
                return {
                    'response': response,
                    'suggestions': ['Tell me more', 'Find other schemes', 'Check eligibility']
                }
            else:
                return {
                    'response': f"😕 No schemes found matching '{search_term}'. Try searching with different keywords or browse all schemes.",
                    'suggestions': ['Show all schemes', 'Help me search', 'Go back']
                }
        
        return {
            'response': "What scheme would you like to search for? Please provide the scheme name.",
            'suggestions': []
        }
    
    def _explain_categories(self) -> dict:
        return {
            'response': "📋 **Social Categories in India:**\n\n• **General**: General category (no reservation)\n• **SC**: Scheduled Caste\n• **ST**: Scheduled Tribe\n• **OBC**: Other Backward Classes\n• **EWS**: Economically Weaker Sections\n\nMany schemes are specifically designed for SC/ST/OBC categories to promote social equality. Some schemes are open to all categories.\n\nWhen filling your profile, select your category for accurate scheme matches.",
            'suggestions': [
                'Find schemes for SC category',
                'Show all category schemes',
                'What about income limits?',
                'Help me find schemes'
            ]
        }
    
    def _list_states(self) -> dict:
        conn = sqlite3.connect('benefits.db')
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT DISTINCT state
            FROM scheme_rules
            WHERE state IS NOT NULL AND state != ''
            ORDER BY state
            LIMIT 20
        """)
        
        states = [row[0] for row in cursor.fetchall()]
        conn.close()
        
        response = "🗺️ **States/Regions with schemes:**\n\n"
        response += ", ".join(states[:15])
        if len(states) > 15:
            response += f"\n...and {len(states) - 15} more states"
        
        response += "\n\n**Central** schemes are available across all states."
        
        return {
            'response': response,
            'suggestions': [
                'Find schemes in Tamil Nadu',
                'Show central schemes',
                'Find schemes for me'
            ]
        }
    
    def _explain_occupations(self) -> dict:
        return {
            'response': "💼 **Occupation Types:**\n\n• **Student**: Scholarships, education support\n• **Farmer**: Agricultural schemes, subsidies\n• **Self-employed**: Business loans, MUDRA schemes\n• **Women**: Women-specific empowerment schemes\n• **Disabled**: Disability assistance programs\n• **Any**: Generic schemes for all occupations\n\nMany schemes are occupation-specific, so selecting the right occupation helps find targeted benefits.",
            'suggestions': [
                'I am a student',
                'Show farmer schemes',
                'Find schemes for me',
                'What about income?'
            ]
        }
    
    def _explain_income(self) -> dict:
        return {
            'response': "💰 **Income Criteria:**\n\nMany schemes have income limits to target economically weaker sections. Common limits:\n\n• **Below Poverty Line (BPL)**: ₹1-2 lakhs/year\n• **Low Income**: ₹2-5 lakhs/year\n• **Middle Income**: ₹5-10 lakhs/year\n• **No Limit**: Many schemes have no income restrictions\n\nEnter your annual household income for accurate matches. You can leave it blank if not sure.\n\n💡 Tip: Many social welfare schemes target those earning less than ₹3 lakhs annually.",
            'suggestions': [
                'Find low-income schemes',
                'I earn 2 lakhs per year',
                'Show all income brackets',
                'Help me find schemes'
            ]
        }
    
    def _count_schemes(self) -> dict:
        conn = sqlite3.connect('benefits.db')
        cursor = conn.cursor()
        
        cursor.execute("SELECT COUNT(*) FROM schemes")
        total = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(DISTINCT state) FROM scheme_rules WHERE state NOT IN ('Central', 'all', 'any')")
        states = cursor.fetchone()[0]
        
        conn.close()
        
        return {
            'response': f"📊 **Database Statistics:**\n\n• **Total Schemes**: {total:,}\n• **States Covered**: {states}+\n• **Categories**: Central + State schemes\n• **Updated**: Regularly\n\nWe track schemes across India - from central government programs to state-specific benefits!",
            'suggestions': [
                'Find schemes for me',
                'Show Tamil Nadu schemes',
                'What about students?',
                'Help'
            ]
        }
    
    def _check_eligibility(self, message: str, session_id: str) -> dict:
        # Try to extract profile info from message
        age_match = re.search(r'\b(\d{1,2})\s*(?:years?|yrs?)?\s*old\b', message)
        state_match = re.search(r'\b(?:from|in|of)\s+([A-Z][a-z\s]+)', message)
        
        profile = {}
        
        if age_match:
            profile['age'] = int(age_match.group(1))
        
        if state_match:
            profile['state'] = state_match.group(1).strip()
        
        # Check for occupation keywords
        if 'student' in message.lower():
            profile['occupation'] = 'student'
        elif 'farmer' in message.lower():
            profile['occupation'] = 'farmer'
        
        # If we have enough info, run matcher
        if 'age' in profile and 'state' in profile:
            profile.setdefault('gender', 'any')
            profile.setdefault('income', None)
            profile.setdefault('category', '')
            
            matches = match_schemes(profile)
            
            response = f"🎯 Based on your profile:\n"
            response += f"• Age: {profile.get('age')}\n"
            response += f"• State: {profile.get('state')}\n"
            if 'occupation' in profile:
                response += f"• Occupation: {profile['occupation']}\n"
            
            response += f"\n✅ **You're eligible for {len(matches)} schemes!**\n\n"
            response += "Top 3 matches:\n"
            for i, scheme in enumerate(matches[:3], 1):
                response += f"{i}. {scheme['scheme_name']}\n"
            
            response += f"\n💡 Fill the complete form to see all {len(matches)} schemes!"
            
            return {
                'response': response,
                'suggestions': [
                    'Fill complete form',
                    'Tell me more about scheme 1',
                    'Search another profile'
                ]
            }
        
        # Not enough info
        return {
            'response': "📝 To check eligibility, I need:\n• Your age\n• Your state\n• Gender (optional)\n• Occupation (optional)\n\nExample: 'I am 25 years old student from Delhi'\n\nOr use the form to fill complete details and get accurate matches!",
            'suggestions': [
                'I am 25 from Mumbai',
                'Fill the form',
                'Help',
                'Show all schemes'
            ]
        }
    
    def _smart_response(self, message: str) -> dict:
        # Try to understand intent and provide helpful response
        if '?' in message:
            return {
                'response': "🤔 I'm not sure I understand that question. Could you rephrase it?\n\nI can help with:\n• Finding schemes\n• Explaining categories/occupations\n• Checking eligibility\n• Searching schemes\n\nTry asking something like 'Find schemes for students' or 'How many schemes are there?'",
                'suggestions': [
                    'Help',
                    'Find schemes',
                    'Show statistics',
                    'Explain categories'
                ]
            }
        
        return {
            'response': "💬 I'm here to help! Try:\n\n• 'Find schemes for me'\n• 'I am 25 years old from Delhi'\n• 'Show farmer schemes'\n• 'What is SC category?'\n• 'How many schemes available?'\n\nWhat would you like to know?",
            'suggestions': [
                'Help',
                'Find schemes',
                'Statistics',
                'Explain eligibility'
            ]
        }


# Global chatbot instance
bot = BenefitsBot()


def get_bot_response(message: str, session_id: str = "default") -> dict:
    """Get response from the chatbot"""
    return bot.process_message(message, session_id)
