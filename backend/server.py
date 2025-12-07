from fastapi import FastAPI, APIRouter, HTTPException
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, ConfigDict
from typing import List, Optional, Dict, Any
import uuid
from datetime import datetime, timezone
import random
import base64
from emergentintegrations.llm.chat import LlmChat
from emergentintegrations.llm.openai.text_to_speech import OpenAITextToSpeech

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Emergent LLM Key
EMERGENT_KEY = os.environ.get('EMERGENT_LLM_KEY')

# Create the main app
app = FastAPI()
api_router = APIRouter(prefix="/api")

# ===== MODELS =====

class DiceRoll(BaseModel):
    dice_type: int  # 4, 6, 8, 10, 12, 20, 100
    count: int = 1
    modifier: int = 0

class DiceRollResult(BaseModel):
    rolls: List[int]
    total: int
    modifier: int
    result: int

class CharacterAbilities(BaseModel):
    strength: int = 10
    dexterity: int = 10
    constitution: int = 10
    intelligence: int = 10
    wisdom: int = 10
    charisma: int = 10

class CharacterSkills(BaseModel):
    acrobatics: bool = False
    animal_handling: bool = False
    arcana: bool = False
    athletics: bool = False
    deception: bool = False
    history: bool = False
    insight: bool = False
    intimidation: bool = False
    investigation: bool = False
    medicine: bool = False
    nature: bool = False
    perception: bool = False
    performance: bool = False
    persuasion: bool = False
    religion: bool = False
    sleight_of_hand: bool = False
    stealth: bool = False
    survival: bool = False

class InventoryItem(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    description: str
    quantity: int = 1
    weight: float = 0.0
    value: int = 0
    equipped: bool = False
    item_type: str = "misc"  # weapon, armor, potion, misc, magical
    properties: Dict[str, Any] = {}

class Character(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    race: str  # Human, Elf, Dwarf, Halfling, Dragonborn, etc.
    character_class: str  # Fighter, Wizard, Rogue, Cleric, etc.
    level: int = 1
    experience: int = 0
    background: str = "Adventurer"
    alignment: str = "Neutral"
    
    # Core stats
    abilities: CharacterAbilities
    max_hp: int
    current_hp: int
    armor_class: int = 10
    proficiency_bonus: int = 2
    
    # Skills
    skills: CharacterSkills = CharacterSkills()
    
    # Combat
    initiative_bonus: int = 0
    speed: int = 30
    
    # Inventory
    inventory: List[InventoryItem] = []
    gold: int = 0
    
    # Spells (for casters)
    spell_slots: Dict[str, int] = {}  # {"1": 2, "2": 1}
    spells_known: List[str] = []
    
    # Description
    appearance: str = ""
    personality: str = ""
    
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class CharacterCreate(BaseModel):
    name: str
    race: str
    character_class: str
    background: str = "Adventurer"
    alignment: str = "Neutral"
    abilities: CharacterAbilities
    appearance: str = ""
    personality: str = ""

class Campaign(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    title: str
    description: str
    type: str  # "predefined" or "ai_generated"
    difficulty: str = "medium"  # easy, medium, hard
    setting: str = "fantasy"  # fantasy, dungeon, urban, wilderness
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class GameMessage(BaseModel):
    role: str  # "player" or "dm"
    content: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    voice_audio: Optional[str] = None  # base64 encoded audio

class GameSession(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    character_id: str
    campaign_id: str
    
    # Game state
    current_location: str = "Starting Area"
    story_context: str = ""
    messages: List[GameMessage] = []
    
    # NPCs encountered
    npcs: List[Dict[str, Any]] = []  # [{"name": "Gandalf", "voice": "echo", "description": "..."}]
    
    # Quest tracking
    active_quests: List[str] = []
    completed_quests: List[str] = []
    
    # Combat state
    in_combat: bool = False
    initiative_order: List[str] = []
    
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    last_played: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class PlayerAction(BaseModel):
    session_id: str
    action: str  # Player's action/message

class DMResponse(BaseModel):
    response: str
    voice_audio: Optional[str] = None
    game_state_updates: Dict[str, Any] = {}

class ItemGenerationRequest(BaseModel):
    item_type: str = "weapon"  # weapon, armor, potion, magical
    rarity: str = "common"  # common, uncommon, rare, legendary

class VoiceRequest(BaseModel):
    text: str
    voice: str = "fable"  # alloy, echo, fable, onyx, nova, shimmer

# ===== AI SERVICE FUNCTIONS =====

async def generate_dm_response(player_action: str, context: str, character_info: str) -> str:
    """Generate DM narrative response using GPT-5.1"""
    system_message = f"""You are an expert Dungeon Master for D&D 5th Edition. You create immersive, 
    engaging narratives for solo players. Be descriptive, dramatic, and follow D&D 5e rules.
    
    Character Info:
    {character_info}
    
    Current Context:
    {context}
    
    Guidelines:
    - Be descriptive and atmospheric
    - Offer multiple options when appropriate
    - Follow D&D 5e rules for combat and checks
    - Create memorable NPCs
    - Build tension and excitement
    - Ask for dice rolls when needed
    """
    
    try:
        response = await openai_chat_completion(
            api_key=EMERGENT_KEY,
            model="gpt-4o",
            messages=[
                {"role": "system", "content": system_message},
                {"role": "user", "content": player_action}
            ],
            temperature=0.8,
            max_tokens=500
        )
        return response['choices'][0]['message']['content']
    except Exception as e:
        logging.error(f"Error generating DM response: {e}")
        raise HTTPException(status_code=500, detail=f"AI generation failed: {str(e)}")

async def generate_campaign(campaign_type: str, difficulty: str, setting: str) -> Dict[str, str]:
    """Generate a new AI campaign"""
    prompt = f"""Create a D&D 5e campaign with the following:
    - Difficulty: {difficulty}
    - Setting: {setting}
    - Type: {campaign_type}
    
    Provide:
    1. Campaign Title (creative and engaging)
    2. Campaign Description (2-3 paragraphs describing the adventure)
    3. Starting scenario (how the adventure begins)
    
    Format as JSON with keys: title, description, starting_scenario
    """
    
    try:
        response = await openai_chat_completion(
            api_key=EMERGENT_KEY,
            model="gpt-4o",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.9,
            max_tokens=800
        )
        content = response['choices'][0]['message']['content']
        # Extract JSON from response
        import json
        # Try to parse as JSON
        try:
            return json.loads(content)
        except:
            # Fallback if not proper JSON
            return {
                "title": "The Mysterious Quest",
                "description": content[:500],
                "starting_scenario": "Your adventure begins..."
            }
    except Exception as e:
        logging.error(f"Error generating campaign: {e}")
        raise HTTPException(status_code=500, detail=f"Campaign generation failed: {str(e)}")

async def generate_magical_item(item_type: str, rarity: str) -> InventoryItem:
    """Generate a unique magical item with AI"""
    prompt = f"""Create a fun and unique D&D 5e magical {item_type} with {rarity} rarity.
    
    Include:
    1. Creative name
    2. Detailed description (appearance and lore)
    3. Special properties or abilities (make them interesting!)
    4. Value in gold pieces
    
    Make it memorable and fun to use. Format as JSON with keys: name, description, properties (object), value (number)
    """
    
    try:
        response = await openai_chat_completion(
            api_key=EMERGENT_KEY,
            model="gpt-4o",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.95,
            max_tokens=400
        )
        content = response['choices'][0]['message']['content']
        import json
        try:
            item_data = json.loads(content)
            return InventoryItem(
                name=item_data.get('name', f'Magical {item_type.title()}'),
                description=item_data.get('description', 'A mysterious item'),
                item_type='magical',
                properties=item_data.get('properties', {}),
                value=item_data.get('value', 100),
                quantity=1
            )
        except:
            return InventoryItem(
                name=f"Enchanted {item_type.title()}",
                description=content[:200],
                item_type='magical',
                value=100
            )
    except Exception as e:
        logging.error(f"Error generating item: {e}")
        raise HTTPException(status_code=500, detail=f"Item generation failed: {str(e)}")

async def generate_voice_narration(text: str, voice: str = "fable") -> str:
    """Generate voice narration using OpenAI TTS"""
    try:
        audio_data = await openai_tts(
            api_key=EMERGENT_KEY,
            text=text,
            voice=voice,
            model="tts-1"
        )
        # Encode to base64
        audio_base64 = base64.b64encode(audio_data).decode('utf-8')
        return audio_base64
    except Exception as e:
        logging.error(f"Error generating voice: {e}")
        return None  # Return None if voice generation fails

# ===== UTILITY FUNCTIONS =====

def calculate_ability_modifier(score: int) -> int:
    """Calculate D&D ability modifier"""
    return (score - 10) // 2

def calculate_ac(character: Character) -> int:
    """Calculate armor class"""
    base_ac = 10 + calculate_ability_modifier(character.abilities.dexterity)
    # Check for armor in inventory
    for item in character.inventory:
        if item.equipped and item.item_type == "armor":
            base_ac += item.properties.get('ac_bonus', 0)
    return base_ac

def calculate_max_hp(character: Character) -> int:
    """Calculate max HP based on class and constitution"""
    hit_dice = {
        "Barbarian": 12, "Fighter": 10, "Paladin": 10, "Ranger": 10,
        "Wizard": 6, "Sorcerer": 6, "Bard": 8, "Cleric": 8,
        "Druid": 8, "Monk": 8, "Rogue": 8, "Warlock": 8
    }
    
    dice = hit_dice.get(character.character_class, 8)
    con_mod = calculate_ability_modifier(character.abilities.constitution)
    
    # First level: max dice + con mod
    hp = dice + con_mod
    
    # Additional levels: average + con mod
    for level in range(2, character.level + 1):
        hp += (dice // 2 + 1) + con_mod
    
    return max(1, hp)  # Minimum 1 HP

# ===== API ENDPOINTS =====

@api_router.get("/")
async def root():
    return {"message": "D&D Dungeon Master API Ready", "version": "1.0"}

# ----- Character Endpoints -----

@api_router.post("/characters", response_model=Character)
async def create_character(input: CharacterCreate):
    """Create a new character"""
    # Calculate initial stats
    max_hp = calculate_max_hp(Character(
        name=input.name,
        race=input.race,
        character_class=input.character_class,
        abilities=input.abilities,
        max_hp=0,
        current_hp=0
    ))
    
    character = Character(
        name=input.name,
        race=input.race,
        character_class=input.character_class,
        background=input.background,
        alignment=input.alignment,
        abilities=input.abilities,
        max_hp=max_hp,
        current_hp=max_hp,
        appearance=input.appearance,
        personality=input.personality,
        initiative_bonus=calculate_ability_modifier(input.abilities.dexterity)
    )
    
    character.armor_class = calculate_ac(character)
    
    # Save to database
    doc = character.model_dump()
    doc['created_at'] = doc['created_at'].isoformat()
    await db.characters.insert_one(doc)
    
    return character

@api_router.get("/characters", response_model=List[Character])
async def get_characters():
    """Get all characters"""
    characters = await db.characters.find({}, {"_id": 0}).to_list(100)
    for char in characters:
        if isinstance(char['created_at'], str):
            char['created_at'] = datetime.fromisoformat(char['created_at'])
    return characters

@api_router.get("/characters/{character_id}", response_model=Character)
async def get_character(character_id: str):
    """Get a specific character"""
    character = await db.characters.find_one({"id": character_id}, {"_id": 0})
    if not character:
        raise HTTPException(status_code=404, detail="Character not found")
    if isinstance(character['created_at'], str):
        character['created_at'] = datetime.fromisoformat(character['created_at'])
    return character

@api_router.put("/characters/{character_id}", response_model=Character)
async def update_character(character_id: str, character: Character):
    """Update a character"""
    doc = character.model_dump()
    doc['created_at'] = doc['created_at'].isoformat()
    await db.characters.update_one({"id": character_id}, {"$set": doc})
    return character

@api_router.delete("/characters/{character_id}")
async def delete_character(character_id: str):
    """Delete a character"""
    result = await db.characters.delete_one({"id": character_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Character not found")
    return {"message": "Character deleted"}

# ----- Campaign Endpoints -----

@api_router.get("/campaigns", response_model=List[Campaign])
async def get_campaigns():
    """Get all available campaigns"""
    # Get saved campaigns
    campaigns = await db.campaigns.find({}, {"_id": 0}).to_list(100)
    for camp in campaigns:
        if isinstance(camp['created_at'], str):
            camp['created_at'] = datetime.fromisoformat(camp['created_at'])
    
    # Add some predefined campaigns if none exist
    if len(campaigns) == 0:
        predefined = [
            Campaign(
                title="The Lost Mines of Phandelver",
                description="A classic D&D adventure. Goblins have ambushed your friend. Track them to their lair and uncover a conspiracy involving the mysterious Wave Echo Cave.",
                type="predefined",
                difficulty="medium",
                setting="fantasy"
            ),
            Campaign(
                title="Curse of Strahd",
                description="Gothic horror in Barovia. Face the vampire lord Strahd von Zarovich in his cursed domain. Escape is not guaranteed.",
                type="predefined",
                difficulty="hard",
                setting="dungeon"
            ),
            Campaign(
                title="Dragon of Icespire Peak",
                description="A white dragon terrorizes the Sword Coast. Unite the towns and defeat the dragon before winter claims more lives.",
                type="predefined",
                difficulty="medium",
                setting="wilderness"
            )
        ]
        
        for camp in predefined:
            doc = camp.model_dump()
            doc['created_at'] = doc['created_at'].isoformat()
            await db.campaigns.insert_one(doc)
        
        campaigns = predefined
    
    return campaigns

@api_router.post("/campaigns/generate", response_model=Campaign)
async def generate_new_campaign(difficulty: str = "medium", setting: str = "fantasy"):
    """Generate a new AI campaign"""
    campaign_data = await generate_campaign("ai_generated", difficulty, setting)
    
    campaign = Campaign(
        title=campaign_data.get('title', 'AI Generated Adventure'),
        description=campaign_data.get('description', 'An AI-crafted adventure awaits...'),
        type="ai_generated",
        difficulty=difficulty,
        setting=setting
    )
    
    doc = campaign.model_dump()
    doc['created_at'] = doc['created_at'].isoformat()
    await db.campaigns.insert_one(doc)
    
    return campaign

# ----- Game Session Endpoints -----

@api_router.post("/sessions/start", response_model=GameSession)
async def start_session(character_id: str, campaign_id: str):
    """Start a new game session"""
    # Verify character exists
    character = await db.characters.find_one({"id": character_id}, {"_id": 0})
    if not character:
        raise HTTPException(status_code=404, detail="Character not found")
    
    # Verify campaign exists
    campaign = await db.campaigns.find_one({"id": campaign_id}, {"_id": 0})
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")
    
    # Generate opening narrative
    opening = f"""Welcome, {character['name']} the {character['race']} {character['character_class']}!
    
You stand at the beginning of a grand adventure: {campaign['title']}.

{campaign['description']}

Your journey begins now. What would you like to do?"""
    
    session = GameSession(
        character_id=character_id,
        campaign_id=campaign_id,
        story_context=campaign['description'],
        messages=[GameMessage(role="dm", content=opening)]
    )
    
    doc = session.model_dump()
    doc['created_at'] = doc['created_at'].isoformat()
    doc['last_played'] = doc['last_played'].isoformat()
    for msg in doc['messages']:
        msg['timestamp'] = msg['timestamp'].isoformat()
    
    await db.sessions.insert_one(doc)
    return session

@api_router.get("/sessions/{session_id}", response_model=GameSession)
async def get_session(session_id: str):
    """Get a game session"""
    session = await db.sessions.find_one({"id": session_id}, {"_id": 0})
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    # Convert timestamps
    if isinstance(session['created_at'], str):
        session['created_at'] = datetime.fromisoformat(session['created_at'])
    if isinstance(session['last_played'], str):
        session['last_played'] = datetime.fromisoformat(session['last_played'])
    for msg in session['messages']:
        if isinstance(msg['timestamp'], str):
            msg['timestamp'] = datetime.fromisoformat(msg['timestamp'])
    
    return session

@api_router.get("/sessions/character/{character_id}", response_model=List[GameSession])
async def get_character_sessions(character_id: str):
    """Get all sessions for a character"""
    sessions = await db.sessions.find({"character_id": character_id}, {"_id": 0}).to_list(100)
    for session in sessions:
        if isinstance(session['created_at'], str):
            session['created_at'] = datetime.fromisoformat(session['created_at'])
        if isinstance(session['last_played'], str):
            session['last_played'] = datetime.fromisoformat(session['last_played'])
        for msg in session['messages']:
            if isinstance(msg['timestamp'], str):
                msg['timestamp'] = datetime.fromisoformat(msg['timestamp'])
    return sessions

@api_router.post("/sessions/{session_id}/action", response_model=DMResponse)
async def player_action(session_id: str, action: PlayerAction):
    """Player takes an action, DM responds"""
    # Get session
    session = await db.sessions.find_one({"id": session_id}, {"_id": 0})
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    # Get character info
    character = await db.characters.find_one({"id": session['character_id']}, {"_id": 0})
    
    # Build context from recent messages
    recent_messages = session['messages'][-5:]  # Last 5 messages
    context = "\n".join([f"{msg['role'].upper()}: {msg['content']}" for msg in recent_messages])
    
    character_info = f"{character['name']}, Level {character['level']} {character['race']} {character['character_class']}"
    
    # Generate DM response
    dm_response_text = await generate_dm_response(action.action, context, character_info)
    
    # Generate voice narration (narrator voice)
    voice_audio = await generate_voice_narration(dm_response_text, voice="fable")
    
    # Add messages to session
    player_msg = GameMessage(role="player", content=action.action)
    dm_msg = GameMessage(role="dm", content=dm_response_text, voice_audio=voice_audio)
    
    session['messages'].append(player_msg.model_dump())
    session['messages'].append(dm_msg.model_dump())
    session['last_played'] = datetime.now(timezone.utc).isoformat()
    
    # Convert timestamps for storage
    for msg in session['messages']:
        if isinstance(msg.get('timestamp'), datetime):
            msg['timestamp'] = msg['timestamp'].isoformat()
    
    # Update session in database
    await db.sessions.update_one({"id": session_id}, {"$set": session})
    
    return DMResponse(
        response=dm_response_text,
        voice_audio=voice_audio,
        game_state_updates={"message_count": len(session['messages'])}
    )

# ----- Dice Rolling Endpoints -----

@api_router.post("/dice/roll", response_model=DiceRollResult)
async def roll_dice(dice_roll: DiceRoll):
    """Roll dice with modifiers"""
    if dice_roll.dice_type not in [4, 6, 8, 10, 12, 20, 100]:
        raise HTTPException(status_code=400, detail="Invalid dice type")
    
    rolls = [random.randint(1, dice_roll.dice_type) for _ in range(dice_roll.count)]
    total = sum(rolls)
    result = total + dice_roll.modifier
    
    return DiceRollResult(
        rolls=rolls,
        total=total,
        modifier=dice_roll.modifier,
        result=result
    )

# ----- Item Generation Endpoints -----

@api_router.post("/items/generate", response_model=InventoryItem)
async def generate_item(request: ItemGenerationRequest):
    """Generate a unique magical item"""
    return await generate_magical_item(request.item_type, request.rarity)

@api_router.post("/characters/{character_id}/inventory")
async def add_item_to_inventory(character_id: str, item: InventoryItem):
    """Add item to character inventory"""
    character = await db.characters.find_one({"id": character_id}, {"_id": 0})
    if not character:
        raise HTTPException(status_code=404, detail="Character not found")
    
    character['inventory'].append(item.model_dump())
    await db.characters.update_one({"id": character_id}, {"$set": {"inventory": character['inventory']}})
    
    return {"message": "Item added", "item": item}

# ----- Voice Generation Endpoints -----

@api_router.post("/voice/generate")
async def generate_voice(request: VoiceRequest):
    """Generate voice narration"""
    audio = await generate_voice_narration(request.text, request.voice)
    return {"audio": audio, "format": "base64_mp3"}

# Include the router
app.include_router(api_router)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

# Logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()