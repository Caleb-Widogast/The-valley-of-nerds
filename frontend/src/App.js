import { useState, useEffect } from 'react';
import '@/App.css';
import axios from 'axios';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

// D&D 5e Data
const RACES = ['Human', 'Elf', 'Dwarf', 'Halfling', 'Dragonborn', 'Gnome', 'Half-Elf', 'Half-Orc', 'Tiefling'];
const CLASSES = ['Barbarian', 'Bard', 'Cleric', 'Druid', 'Fighter', 'Monk', 'Paladin', 'Ranger', 'Rogue', 'Sorcerer', 'Warlock', 'Wizard'];
const ALIGNMENTS = ['Lawful Good', 'Neutral Good', 'Chaotic Good', 'Lawful Neutral', 'Neutral', 'Chaotic Neutral', 'Lawful Evil', 'Neutral Evil', 'Chaotic Evil'];
const BACKGROUNDS = ['Acolyte', 'Criminal', 'Folk Hero', 'Noble', 'Sage', 'Soldier', 'Merchant', 'Entertainer', 'Outlander', 'Hermit'];
const VOICES = [
  { value: 'fable', label: 'Fable (Narrator)', description: 'Warm storytelling' },
  { value: 'onyx', label: 'Onyx (Villain)', description: 'Deep dramatic' },
  { value: 'echo', label: 'Echo (Wise)', description: 'Authoritative' },
  { value: 'nova', label: 'Nova (Female)', description: 'Energetic' },
  { value: 'shimmer', label: 'Shimmer (Female)', description: 'Soft ethereal' },
  { value: 'alloy', label: 'Alloy (Neutral)', description: 'Balanced' }
];

function App() {
  const [view, setView] = useState('home'); // home, create, characters, session, campaigns
  const [characters, setCharacters] = useState([]);
  const [campaigns, setCampaigns] = useState([]);
  const [selectedCharacter, setSelectedCharacter] = useState(null);
  const [selectedCampaign, setSelectedCampaign] = useState(null);
  const [currentSession, setCurrentSession] = useState(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    loadCharacters();
    loadCampaigns();
  }, []);

  const loadCharacters = async () => {
    try {
      const response = await axios.get(`${API}/characters`);
      setCharacters(response.data);
    } catch (error) {
      console.error('Error loading characters:', error);
    }
  };

  const loadCampaigns = async () => {
    try {
      const response = await axios.get(`${API}/campaigns`);
      setCampaigns(response.data);
    } catch (error) {
      console.error('Error loading campaigns:', error);
    }
  };

  return (
    <div className="app">
      {view === 'home' && <HomePage setView={setView} characters={characters} />}
      {view === 'create' && <CharacterCreation setView={setView} onCharacterCreated={loadCharacters} />}
      {view === 'characters' && <CharacterList characters={characters} setView={setView} setSelectedCharacter={setSelectedCharacter} loadCharacters={loadCharacters} />}
      {view === 'campaigns' && <CampaignBrowser campaigns={campaigns} setView={setView} selectedCharacter={selectedCharacter} setCurrentSession={setCurrentSession} loadCampaigns={loadCampaigns} />}
      {view === 'session' && <GameSession session={currentSession} setView={setView} />}
    </div>
  );
}

// ===== HOME PAGE =====
function HomePage({ setView, characters }) {
  return (
    <div className="page home-page">
      <div className="scroll-container">
        <div className="title-banner">
          <h1 className="main-title" data-testid="main-title">Dungeon Master</h1>
          <p className="subtitle">AI-Powered Solo D&D 5e Adventures</p>
        </div>

        <div className="character-slots" data-testid="character-slots">
          <h2>Character Slots</h2>
          <div className="slots-grid">
            {characters.slice(0, 6).map((char, idx) => (
              <div key={char.id} className="character-slot filled" data-testid={`character-slot-${idx}`} onClick={() => setView('campaigns')}>
                <div className="slot-header">
                  <span className="slot-number">#{idx + 1}</span>
                </div>
                <div className="slot-content">
                  <h3>{char.name}</h3>
                  <p>Level {char.level} {char.race} {char.character_class}</p>
                  <div className="hp-bar">
                    <div className="hp-fill" style={{ width: `${(char.current_hp / char.max_hp) * 100}%` }}></div>
                    <span>{char.current_hp}/{char.max_hp} HP</span>
                  </div>
                </div>
              </div>
            ))}
            {[...Array(Math.max(0, 6 - characters.length))].map((_, idx) => (
              <div key={`empty-${idx}`} className="character-slot empty" data-testid={`empty-slot-${idx}`} onClick={() => setView('create')}>
                <div className="plus-icon">+</div>
                <p>Create Character</p>
              </div>
            ))}
          </div>
        </div>

        <div className="home-actions">
          <button className="btn btn-primary" data-testid="create-character-btn" onClick={() => setView('create')}>Create New Character</button>
          <button className="btn btn-secondary" data-testid="view-characters-btn" onClick={() => setView('characters')}>View All Characters</button>
        </div>
      </div>
    </div>
  );
}

// ===== CHARACTER CREATION =====
function CharacterCreation({ setView, onCharacterCreated }) {
  const [step, setStep] = useState(1);
  const [formData, setFormData] = useState({
    name: '',
    race: 'Human',
    character_class: 'Fighter',
    background: 'Folk Hero',
    alignment: 'Neutral Good',
    abilities: { strength: 10, dexterity: 10, constitution: 10, intelligence: 10, wisdom: 10, charisma: 10 },
    appearance: '',
    personality: ''
  });
  const [pointsRemaining, setPointsRemaining] = useState(27);

  const calculateModifier = (score) => Math.floor((score - 10) / 2);

  const adjustAbility = (ability, delta) => {
    const current = formData.abilities[ability];
    const newValue = current + delta;
    if (newValue < 8 || newValue > 15) return;
    
    const currentCost = getPointCost(current);
    const newCost = getPointCost(newValue);
    const costDiff = newCost - currentCost;
    
    if (pointsRemaining - costDiff < 0) return;
    
    setFormData({
      ...formData,
      abilities: { ...formData.abilities, [ability]: newValue }
    });
    setPointsRemaining(pointsRemaining - costDiff);
  };

  const getPointCost = (score) => {
    const costs = { 8: 0, 9: 1, 10: 2, 11: 3, 12: 4, 13: 5, 14: 7, 15: 9 };
    return costs[score] || 0;
  };

  const handleSubmit = async () => {
    try {
      await axios.post(`${API}/characters`, formData);
      onCharacterCreated();
      setView('home');
    } catch (error) {
      console.error('Error creating character:', error);
      alert('Failed to create character');
    }
  };

  return (
    <div className="page creation-page">
      <div className="scroll-container">
        <h1 className="page-title" data-testid="character-creation-title">Create Your Hero</h1>
        <div className="progress-steps">
          <div className={`step ${step >= 1 ? 'active' : ''}`}>1. Basics</div>
          <div className={`step ${step >= 2 ? 'active' : ''}`}>2. Abilities</div>
          <div className={`step ${step >= 3 ? 'active' : ''}`}>3. Details</div>
        </div>

        {step === 1 && (
          <div className="form-section" data-testid="basics-section">
            <div className="form-group">
              <label>Character Name</label>
              <input type="text" className="input" data-testid="character-name-input" value={formData.name} onChange={(e) => setFormData({ ...formData, name: e.target.value })} placeholder="Enter name..." />
            </div>

            <div className="form-group">
              <label>Race</label>
              <select className="select" data-testid="race-select" value={formData.race} onChange={(e) => setFormData({ ...formData, race: e.target.value })}>
                {RACES.map(race => <option key={race} value={race}>{race}</option>)}
              </select>
            </div>

            <div className="form-group">
              <label>Class</label>
              <select className="select" data-testid="class-select" value={formData.character_class} onChange={(e) => setFormData({ ...formData, character_class: e.target.value })}>
                {CLASSES.map(cls => <option key={cls} value={cls}>{cls}</option>)}
              </select>
            </div>

            <div className="form-group">
              <label>Background</label>
              <select className="select" data-testid="background-select" value={formData.background} onChange={(e) => setFormData({ ...formData, background: e.target.value })}>
                {BACKGROUNDS.map(bg => <option key={bg} value={bg}>{bg}</option>)}
              </select>
            </div>

            <div className="form-group">
              <label>Alignment</label>
              <select className="select" data-testid="alignment-select" value={formData.alignment} onChange={(e) => setFormData({ ...formData, alignment: e.target.value })}>
                {ALIGNMENTS.map(align => <option key={align} value={align}>{align}</option>)}
              </select>
            </div>

            <button className="btn btn-primary" data-testid="next-step-1-btn" onClick={() => setStep(2)}>Next: Abilities</button>
          </div>
        )}

        {step === 2 && (
          <div className="form-section" data-testid="abilities-section">
            <div className="points-display">
              <h3>Points Remaining: <span className="points-value">{pointsRemaining}</span></h3>
              <p className="hint">Point Buy: Scores range from 8-15</p>
            </div>

            <div className="abilities-grid">
              {Object.keys(formData.abilities).map(ability => (
                <div key={ability} className="ability-adjuster" data-testid={`ability-${ability}`}>
                  <label>{ability.toUpperCase()}</label>
                  <div className="adjuster-controls">
                    <button className="btn-small" data-testid={`${ability}-decrease`} onClick={() => adjustAbility(ability, -1)}>-</button>
                    <div className="ability-value">
                      <span className="score">{formData.abilities[ability]}</span>
                      <span className="modifier">({calculateModifier(formData.abilities[ability]) >= 0 ? '+' : ''}{calculateModifier(formData.abilities[ability])})</span>
                    </div>
                    <button className="btn-small" data-testid={`${ability}-increase`} onClick={() => adjustAbility(ability, 1)}>+</button>
                  </div>
                </div>
              ))}
            </div>

            <div className="form-actions">
              <button className="btn btn-secondary" data-testid="back-step-2-btn" onClick={() => setStep(1)}>Back</button>
              <button className="btn btn-primary" data-testid="next-step-2-btn" onClick={() => setStep(3)}>Next: Details</button>
            </div>
          </div>
        )}

        {step === 3 && (
          <div className="form-section" data-testid="details-section">
            <div className="form-group">
              <label>Appearance</label>
              <textarea className="textarea" data-testid="appearance-input" value={formData.appearance} onChange={(e) => setFormData({ ...formData, appearance: e.target.value })} placeholder="Describe your character's appearance..." rows={3}></textarea>
            </div>

            <div className="form-group">
              <label>Personality</label>
              <textarea className="textarea" data-testid="personality-input" value={formData.personality} onChange={(e) => setFormData({ ...formData, personality: e.target.value })} placeholder="What drives your character? Their ideals, bonds, and flaws..." rows={3}></textarea>
            </div>

            <div className="character-summary">
              <h3>Character Summary</h3>
              <p><strong>Name:</strong> {formData.name || 'Unnamed Hero'}</p>
              <p><strong>Race & Class:</strong> {formData.race} {formData.character_class}</p>
              <p><strong>Background:</strong> {formData.background}</p>
              <p><strong>Alignment:</strong> {formData.alignment}</p>
            </div>

            <div className="form-actions">
              <button className="btn btn-secondary" data-testid="back-step-3-btn" onClick={() => setStep(2)}>Back</button>
              <button className="btn btn-primary" data-testid="create-character-submit-btn" onClick={handleSubmit} disabled={!formData.name}>Create Character</button>
            </div>
          </div>
        )}

        <button className="btn-cancel" data-testid="cancel-creation-btn" onClick={() => setView('home')}>Cancel</button>
      </div>
    </div>
  );
}

// ===== CHARACTER LIST =====
function CharacterList({ characters, setView, setSelectedCharacter, loadCharacters }) {
  const handleDelete = async (id) => {
    if (window.confirm('Delete this character?')) {
      try {
        await axios.delete(`${API}/characters/${id}`);
        loadCharacters();
      } catch (error) {
        console.error('Error deleting character:', error);
      }
    }
  };

  const handleSelect = (char) => {
    setSelectedCharacter(char);
    setView('campaigns');
  };

  return (
    <div className="page list-page">
      <div className="scroll-container">
        <h1 className="page-title" data-testid="character-list-title">Your Characters</h1>
        <div className="character-grid">
          {characters.map((char, idx) => (
            <div key={char.id} className="character-card" data-testid={`character-card-${idx}`}>
              <div className="card-header">
                <h3>{char.name}</h3>
                <span className="level-badge">Level {char.level}</span>
              </div>
              <div className="card-body">
                <p className="char-info">{char.race} {char.character_class}</p>
                <p className="char-background">{char.background}</p>
                <div className="stats-row">
                  <div className="stat">
                    <span className="stat-label">HP</span>
                    <span className="stat-value">{char.current_hp}/{char.max_hp}</span>
                  </div>
                  <div className="stat">
                    <span className="stat-label">AC</span>
                    <span className="stat-value">{char.armor_class}</span>
                  </div>
                </div>
              </div>
              <div className="card-actions">
                <button className="btn btn-primary" data-testid={`select-character-${idx}-btn`} onClick={() => handleSelect(char)}>Select</button>
                <button className="btn btn-danger" data-testid={`delete-character-${idx}-btn`} onClick={() => handleDelete(char.id)}>Delete</button>
              </div>
            </div>
          ))}
        </div>
        <button className="btn btn-secondary" data-testid="back-to-home-btn" onClick={() => setView('home')}>Back to Home</button>
      </div>
    </div>
  );
}

// ===== CAMPAIGN BROWSER =====
function CampaignBrowser({ campaigns, setView, selectedCharacter, setCurrentSession, loadCampaigns }) {
  const [generating, setGenerating] = useState(false);

  const handleGenerateCampaign = async () => {
    setGenerating(true);
    try {
      await axios.post(`${API}/campaigns/generate`, null, { params: { difficulty: 'medium', setting: 'fantasy' } });
      loadCampaigns();
    } catch (error) {
      console.error('Error generating campaign:', error);
    }
    setGenerating(false);
  };

  const handleStartCampaign = async (campaign) => {
    if (!selectedCharacter) {
      alert('Please select a character first');
      setView('characters');
      return;
    }

    try {
      const response = await axios.post(`${API}/sessions/start`, null, {
        params: { character_id: selectedCharacter.id, campaign_id: campaign.id }
      });
      setCurrentSession(response.data);
      setView('session');
    } catch (error) {
      console.error('Error starting session:', error);
      alert('Failed to start session');
    }
  };

  return (
    <div className="page campaigns-page">
      <div className="scroll-container">
        <h1 className="page-title" data-testid="campaigns-title">Choose Your Adventure</h1>
        {selectedCharacter && (
          <div className="selected-character" data-testid="selected-character-display">
            <p>Playing as: <strong>{selectedCharacter.name}</strong> (Level {selectedCharacter.level} {selectedCharacter.race} {selectedCharacter.character_class})</p>
          </div>
        )}

        <div className="campaigns-grid">
          {campaigns.map((campaign, idx) => (
            <div key={campaign.id} className="campaign-card" data-testid={`campaign-card-${idx}`}>
              <div className="campaign-type">{campaign.type === 'predefined' ? '📜 Classic Module' : '🤖 AI Generated'}</div>
              <h3>{campaign.title}</h3>
              <p className="campaign-desc">{campaign.description}</p>
              <div className="campaign-meta">
                <span className="badge">{campaign.difficulty}</span>
                <span className="badge">{campaign.setting}</span>
              </div>
              <button className="btn btn-primary" data-testid={`start-campaign-${idx}-btn`} onClick={() => handleStartCampaign(campaign)}>Begin Adventure</button>
            </div>
          ))}
        </div>

        <div className="campaign-actions">
          <button className="btn btn-generate" data-testid="generate-campaign-btn" onClick={handleGenerateCampaign} disabled={generating}>
            {generating ? 'Generating...' : '✨ Generate New AI Campaign'}
          </button>
        </div>

        <button className="btn btn-secondary" data-testid="back-from-campaigns-btn" onClick={() => setView('home')}>Back to Home</button>
      </div>
    </div>
  );
}

// ===== GAME SESSION =====
function GameSession({ session, setView }) {
  const [messages, setMessages] = useState(session?.messages || []);
  const [playerInput, setPlayerInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [diceRoll, setDiceRoll] = useState(null);
  const [showDice, setShowDice] = useState(false);
  const [audioPlaying, setAudioPlaying] = useState(false);

  useEffect(() => {
    if (session) {
      setMessages(session.messages);
    }
  }, [session]);

  const handleSendAction = async () => {
    if (!playerInput.trim()) return;

    setLoading(true);
    try {
      const response = await axios.post(`${API}/sessions/${session.id}/action`, {
        session_id: session.id,
        action: playerInput
      });

      setMessages([...messages, 
        { role: 'player', content: playerInput, timestamp: new Date() },
        { role: 'dm', content: response.data.response, timestamp: new Date(), voice_audio: response.data.voice_audio }
      ]);

      // Auto-play voice if available
      if (response.data.voice_audio) {
        playAudio(response.data.voice_audio);
      }

      setPlayerInput('');
    } catch (error) {
      console.error('Error sending action:', error);
      alert('Failed to send action');
    }
    setLoading(false);
  };

  const playAudio = (base64Audio) => {
    setAudioPlaying(true);
    const audio = new Audio(`data:audio/mp3;base64,${base64Audio}`);
    audio.onended = () => setAudioPlaying(false);
    audio.play();
  };

  const handleDiceRoll = async (diceType) => {
    try {
      const response = await axios.post(`${API}/dice/roll`, {
        dice_type: diceType,
        count: 1,
        modifier: 0
      });
      setDiceRoll({ type: diceType, ...response.data });
      setShowDice(true);
      setTimeout(() => setShowDice(false), 3000);
    } catch (error) {
      console.error('Error rolling dice:', error);
    }
  };

  if (!session) {
    return (
      <div className="page">
        <div className="scroll-container">
          <h1>No active session</h1>
          <button className="btn btn-primary" onClick={() => setView('home')}>Return Home</button>
        </div>
      </div>
    );
  }

  return (
    <div className="page session-page">
      <div className="session-container">
        <div className="session-header" data-testid="session-header">
          <h2>Adventure in Progress</h2>
          <button className="btn-small btn-exit" data-testid="exit-session-btn" onClick={() => setView('home')}>Exit</button>
        </div>

        <div className="chat-container" data-testid="chat-container">
          {messages.map((msg, idx) => (
            <div key={idx} className={`message ${msg.role}`} data-testid={`message-${idx}`}>
              <div className="message-header">
                <span className="role">{msg.role === 'player' ? '🗡️ You' : '🎲 Dungeon Master'}</span>
              </div>
              <div className="message-content">{msg.content}</div>
              {msg.voice_audio && (
                <button className="btn-voice" data-testid={`play-audio-${idx}`} onClick={() => playAudio(msg.voice_audio)}>🔊 Play Narration</button>
              )}
            </div>
          ))}
          {loading && <div className="message dm loading" data-testid="loading-message"><div className="typing-indicator"><span></span><span></span><span></span></div></div>}
        </div>

        <div className="dice-roller" data-testid="dice-roller">
          <h4>Quick Dice:</h4>
          <div className="dice-buttons">
            {[4, 6, 8, 10, 12, 20].map(dice => (
              <button key={dice} className="btn-dice" data-testid={`roll-d${dice}-btn`} onClick={() => handleDiceRoll(dice)}>d{dice}</button>
            ))}
          </div>
          {showDice && diceRoll && (
            <div className="dice-result" data-testid="dice-result">
              <span className="dice-animation">🎲</span>
              <span>Rolled d{diceRoll.type}: <strong>{diceRoll.result}</strong></span>
            </div>
          )}
        </div>

        <div className="input-area" data-testid="input-area">
          <textarea 
            className="action-input" 
            data-testid="action-input"
            value={playerInput} 
            onChange={(e) => setPlayerInput(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && !e.shiftKey && (e.preventDefault(), handleSendAction())}
            placeholder="What do you do? (Shift+Enter for new line)"
            rows={3}
            disabled={loading}
          />
          <button className="btn btn-action" data-testid="send-action-btn" onClick={handleSendAction} disabled={loading || !playerInput.trim()}>
            {loading ? 'Waiting...' : 'Take Action'}
          </button>
        </div>

        {audioPlaying && <div className="audio-indicator" data-testid="audio-indicator">🔊 Narration Playing...</div>}
      </div>
    </div>
  );
}

export default App;