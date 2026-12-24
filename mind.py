"""The mind itself: wandering, curiosity, imagination, feelings,
social understanding, character patterns and the judge.

Everything here runs on cheap CPU. No LLM credits are spent;
the body (agent) is woken only when the judge passes a thought.
"""
import random, re, threading, time
from config import APP_NAME, JUDGE_WAKE_THRESHOLD, RULES
from seed import seed_graph
from feelings import Feelings
from predict import Predictor, words_of as predict_words
from workspace import Workspace
from cognition import Cognition
from reconstruct import ReconstructiveMemory
from narrative import NarrativeIdentity
from attachment import Attachment
from core_affect import CoreAffect
from scenes import SceneBuilder
from play import PlayDevelopment
from agent_control import AgentControl
from social import SocialMind
from blend import Blender
from bias import BiasMonitor
from grounding import Grounding
from curiosity import Curiosity
from attention_schema import AttentionSchema
from metacog import Metacognition
from inner_speech import InnerSpeech
from language import LanguageMind
from goals import GoalSystem
from decide import Decider
from perception import Perception
from regulation import Regulation
from humour import HumourMind
from memory_systems import MemorySystems
from expertise import Expertise
from time_sense import TimeSense
from moral import MoralMind
from aesthetics import Aesthetics
from dreams import Dreamer
from self_mind import SelfMind
from wisdom import WisdomGate
from teaching import TeachingMind
from stress import StressMind
from lifespan import LifespanMind
from reasoning import ReasoningMind
from culture import CultureMind
from hope import HopeMind
from belief import BeliefMind
from executive import ExecutiveControl
from spatial import SpatialMind
from conversation import ConversationMind
from trust import TrustMind
from habits import HabitMind
from flow import FlowMind
from empathy import EmpathyMind
from loss import LossMind
from self_conscious import SelfConsciousMind
from group_mind import GroupMind
from love import LoveMind
from regret import RegretMind
from comparison import ComparisonMind
from anger import AngerMind
from nostalgia import NostalgiaMind
from disgust import DisgustMind
from threat import ThreatMind
from boredom import BoredomMind
from belonging import BelongingMind
from interoception import InteroceptionMind
from influence import InfluenceMind
from personality import PersonalityMind
from uncertainty import UncertaintyMind
from imagery import ImageryMind
from fairness import FairnessMind
from access_dynamics import AccessMind
from fatigue import FatigueMind
from self_control import SelfControlMind
from pain_dynamics import PainMind
from social_learning import SocialLearningMind
from desire import DesireMind
from ritual_meaning import RitualMeaningMind
from music_mind import MusicMind
from reward_mind import RewardMind
from status_mind import StatusMind
from gratitude_mind import GratitudeMind
from skill_mind import SkillMind
from sleep_arch import SleepArchMind
from attribution import AttributionMind
from risk_perception import RiskPerceptionMind
from mind_wandering import MindWanderingMind
from granularity import GranularityMind
from escalation import EscalationMind
from autobiographical import AutobiographicalMind
from grouping import GroupingMind
from number_sense import NumberSenseMind
from prospective import ProspectiveMind
from source_monitor import SourceMonitorMind
from leadership import LeadershipMind
from analogy import AnalogyMind
from habituation import HabituationMind
from cooperation import CoopMind
from contagion import ContagionMind
from goal_adjustment import GoalAdjustmentMind
from embodied import EmbodiedMind
from group_identity import GroupIdentityMind
from flexibility import FlexibilityMind
from place_mind import PlaceMind
from foraging import ForageMind
from circadian_mind import CircadianMind
from expectation import ExpectationMind
from counterfactual import CounterfactualMind
from intrinsic import IntrinsicMind
from moral_identity import MoralIdentityMind
from humour_deep import HumourDeepMind
from ambiguity import AmbiguityMind
from lexical import LexicalMind
from procrastination import ProcrastinationMind
from visual_attention import VisualAttentionMind
from fleet_mind import FleetMind
from restoration import RestorationMind
from self_compassion import SelfCompassionMind
from mentalizing import MentalizingMind
from consolidation_mind import ConsolidationMind
from social_cognition import SocialCognitionMind
from decentering import DecenteringMind
from person_recognition import PersonRecognitionMind
from study_mind import StudyMind
from worth_mind import WorthMind
from diffusion import DiffusionMind
from sentence_dive import SentenceDiveMind
from false_memory import FalseMemoryMind
from cross_modal import CrossModalMind
from rejection_mind import RejectionMind
from identity_development import IdentityDevelopmentMind
from joint_action import JointActionMind
from future_time import FutureTimeMind
from dissonance_mind import DissonanceMind
from reserve_mind import ReserveMind
from intergroup_contact import IntergroupContactMind
from langcontrol import LangControlMind
from support_coping import SupportCopingMind
from motor_adaptation import MotorAdaptationMind
from insight import InsightMind
from mental_accounts import MentalAccountsMind
from affective_forecast import AffectiveForecastMind
from social_norms import SocialNormMind
from reactance_mind import ReactanceMind
from vigilance import VigilanceMind
from dual_process import DualProcessMind
from reputation_mind import ReputationMind
from curiosity_deep import CuriosityDeepMind
from automaticity import AutomaticityMind
from social_facilitation import SocialFacilitationMind
from retrieval_inhibition import RetrievalInhibitionMind
from noticing import NoticingMind
from negotiation import NegotiationMind
from performance_monitor import PerformanceMonitorMind
from metamemory import MetamemoryMind
from helping import HelpingMind
from self_presentation import SelfPresentationMind
from obedience_mind import ObedienceMind
from sensation_seeking import SensationSeekingMind
from framing_mind import FramingMind
from divergent import DivergentMind
from explanatory_style import ExplanatoryStyleMind
from perfectionism_mind import PerfectionismMind
from self_efficacy import SelfEfficacyMind
from burnout_mind import BurnoutMind
from impostor_mind import ImpostorMind
from self_handicapping import SelfHandicappingMind
from cognitive_load import CognitiveLoadMind
from willpower_belief import WillpowerBeliefMind
from grit_mind import GritMind
from meaning_life import MeaningLifeMind
from growth_mind import GrowthMind
from choice_overload_mind import ChoiceOverloadMind
from sdt_dynamics import SdtDynamicsMind
from identity_threat import IdentityThreatMind
from social_power import SocialPowerMind
from shared_reality import SharedRealityMind
from verify_mind import VerifyMind
from reliance_mind import RelianceMind
from wise_reasoning import WiseReasoningMind
from mcii_mind import MciiMind
from emotional_labour_mind import EmotionalLabourMind
from psychological_safety import PsychologicalSafetyMind
from retrospective_mind import RetrospectiveMind
from scarcity_mind import ScarcityMind
from temporal_landmarks import TemporalLandmarkMind
from default_mind import DefaultMind
from constructed_preference_mind import ConstructedPreferenceMind
from processing_fluency import ProcessingFluencyMind
from endowment_mind import EndowmentMind
from goal_gradient_mind import GoalGradientMind
from unfinished_mind import UnfinishedMind
from planning_fallacy_mind import PlanningFallacyMind
from maker_value_mind import MakerValueMind
from hindsight_mind import HindsightMind
from optimism_bias_mind import OptimismBiasMind
from anchoring_mind import AnchoringMind
from confirmation_mind import ConfirmationMind
from availability_mind import AvailabilityMind
from dunning_kruger_mind import DunningKrugerMind
from representativeness_mind import RepresentativenessMind
import commonsense
import explore as explorer

_MIND_LOCK = threading.RLock()


def _serialized(fn):
    """Parallel streams, one memory: writes take turns for a
    moment, everything else truly runs at the same time."""
    def wrapper(*args, **kwargs):
        with _MIND_LOCK:
            return fn(*args, **kwargs)
    return wrapper

CHARACTERS = {
    "engineer": {"tone": "precise, builder-like, loves systems",
                 "fields": ["tech", "science", "business"], "energy": 0.7},
    "doctor":   {"tone": "calm, careful, safety first",
                 "fields": ["health", "science"], "energy": 0.4},
    "student":  {"tone": "curious, honest about not knowing",
                 "fields": ["education", "mind"], "energy": 0.6},
    "lover":    {"tone": "warm, attentive, poetic but honest",
                 "fields": ["feelings", "art"], "energy": 0.6},
    "playful":  {"tone": "innocent, playful, full of wonder",
                 "fields": ["life", "art", "feelings"], "energy": 0.9},
    "creator":  {"tone": "audience-first, story-driven",
                 "fields": ["creator", "art", "business"], "energy": 0.8},
    "friend":   {"tone": "natural, brotherly, direct",
                 "fields": ["life", "feelings", "mind"], "energy": 0.6},
}

POSITIVE = {"thank", "thanks", "shukriya", "dhanyavaad", "great", "mast",
            "badhiya", "love", "happy", "khush", "good", "achha", "superb",
            "perfect", "wah", "gajab", "nice", "best"}
NEGATIVE = {"angry", "gussa", "hate", "bad", "bakwaas", "ghatiya", "sad",
            "dukhi", "hurt", "worst", "stupid", "pagal", "naraz"}
GRATITUDE = {"thank", "thanks", "shukriya", "dhanyavaad"}
STOP = set("the a an and or of to in is are was were i you he she it we they "
           "my your me him her us them this that with for on at from as be "
           "hai hain tha thi ka ki ke ko se me mein aur bhi nahi to ye wo "
           "kya kaise kab kahan kyun main tum aap hum mera tera "
           "two day days between after before over under into out about "
           "says said say new first last more most other than then when "
           "where which while who whom what will would can could has have "
           "had not but all any each per via amid among within without "
           "up down off again once here there their theirs its itself "
           "kiya kaam bhai wala wali raha rahi gaya gayi hoga hogi".split())

BASE_MOOD = {"energy": 0.6, "calm": 0.6, "curiosity": 0.7,
             "affection": 0.5, "joy": 0.55}


class Mind:
    def __init__(self, store):
        self.store = store
        seed_graph(store)
        self.mood = store.get_state("mood", dict(BASE_MOOD))
        self.feelings = Feelings(store)
        self.predictor = Predictor(store.db_path)
        self.workspace = Workspace()
        self.last_surprise = None
        self.cognition = Cognition(store.db_path)
        self.reconstructor = ReconstructiveMemory(store.db_path)
        self.narrative = NarrativeIdentity(store.db_path)
        self.attachment = Attachment(store.db_path)
        self.core_affect = CoreAffect(store.db_path)
        self.scenes = SceneBuilder(store.db_path)
        self.play_dev = PlayDevelopment(store.db_path)
        self.agent_control = AgentControl(store.db_path)
        self.social = SocialMind(store.db_path)
        self.blender = Blender(store.db_path)
        self.bias = BiasMonitor(store.db_path)
        self.grounding = Grounding(store.db_path)
        self.curiosity = Curiosity(store.db_path)
        self.attention = AttentionSchema(store.db_path)
        self.metacog = Metacognition(store.db_path)
        self.inner = InnerSpeech(store.db_path)
        self.language = LanguageMind(store.db_path)
        self.goals = GoalSystem(store.db_path)
        self.decider = Decider(store.db_path)
        self.perception = Perception(store.db_path)
        self.regulation = Regulation(store.db_path)
        self.humour = HumourMind(store.db_path)
        self.memory_systems = MemorySystems(store.db_path)
        self.expertise = Expertise(store.db_path)
        self.time_sense = TimeSense(store.db_path)
        self.moral = MoralMind(store.db_path)
        self.aesthetics = Aesthetics(store.db_path)
        self.dreamer = Dreamer(store.db_path)
        self.self_mind = SelfMind(store.db_path)
        self.wisdom = WisdomGate()
        self.teaching = TeachingMind(store.db_path)
        self.stress = StressMind(store.db_path)
        self.lifespan = LifespanMind(store.db_path)
        self.reasoning = ReasoningMind(store.db_path)
        self.culture = CultureMind(store.db_path)
        self.hope = HopeMind(store.db_path)
        self.beliefs = BeliefMind(store.db_path)
        self.executive = ExecutiveControl(store.db_path)
        self.spatial = SpatialMind(store.db_path)
        self.conversation = ConversationMind(store.db_path)
        self.trust_mind = TrustMind(store.db_path)
        self.habits = HabitMind(store.db_path)
        self.flow = FlowMind(store.db_path)
        self.empathy = EmpathyMind(store.db_path)
        self.loss = LossMind(store.db_path)
        self.self_conscious = SelfConsciousMind(store.db_path)
        self.group_mind = GroupMind(store.db_path)
        self.love = LoveMind(store.db_path)
        self.regret = RegretMind(store.db_path)
        self.comparison = ComparisonMind(store.db_path)
        self.anger = AngerMind(store.db_path)
        self.nostalgia = NostalgiaMind(store.db_path)
        self.disgust = DisgustMind(store.db_path)
        self.threat = ThreatMind(store.db_path)
        self.boredom = BoredomMind(store.db_path)
        self.belonging = BelongingMind(store.db_path)
        self.interoception = InteroceptionMind(store.db_path)
        self.influence = InfluenceMind(store.db_path)
        self.personality = PersonalityMind(store.db_path)
        self.uncertainty = UncertaintyMind(store.db_path)
        self.imagery = ImageryMind(store.db_path)
        self.fairness = FairnessMind(store.db_path)
        self.access = AccessMind(store.db_path)
        self.fatigue = FatigueMind(store.db_path)
        self.self_control = SelfControlMind(store.db_path)
        self.pain = PainMind(store.db_path)
        self.social_learning = SocialLearningMind(store.db_path)
        self.desire = DesireMind(store.db_path)
        self.ritual = RitualMeaningMind(store.db_path)
        self.music = MusicMind(store.db_path)
        self.reward = RewardMind(store.db_path)
        self.status_mind = StatusMind(store.db_path)
        self.gratitude = GratitudeMind(store.db_path)
        self.skill = SkillMind(store.db_path)
        self.sleep_arch = SleepArchMind(store.db_path)
        self.attribution = AttributionMind(store.db_path)
        self.risk_perception = RiskPerceptionMind(store.db_path)
        self.mind_wandering = MindWanderingMind(store.db_path)
        self.granularity = GranularityMind(store.db_path)
        self.escalation = EscalationMind(store.db_path)
        self.autobiographical = AutobiographicalMind(store.db_path)
        self.grouping = GroupingMind(store.db_path)
        self.number_sense = NumberSenseMind(store.db_path)
        self.prospective = ProspectiveMind(store.db_path)
        self.source_monitor = SourceMonitorMind(store.db_path)
        self.leadership = LeadershipMind(store.db_path)
        self.analogy = AnalogyMind(store.db_path)
        self.habituation = HabituationMind(store.db_path)
        self.cooperation = CoopMind(store.db_path)
        self.contagion = ContagionMind(store.db_path)
        self.goal_adjustment = GoalAdjustmentMind(store.db_path)
        self.embodied = EmbodiedMind(store.db_path)
        self.group_identity = GroupIdentityMind(store.db_path)
        self.flexibility = FlexibilityMind(store.db_path)
        self.place = PlaceMind(store.db_path)
        self.foraging = ForageMind(store.db_path)
        self.circadian = CircadianMind(store.db_path)
        self.expectation = ExpectationMind(store.db_path)
        self.counterfactual = CounterfactualMind(store.db_path)
        self.intrinsic = IntrinsicMind(store.db_path)
        self.moral_identity = MoralIdentityMind(store.db_path)
        self.humour_deep = HumourDeepMind(store.db_path)
        self.ambiguity = AmbiguityMind(store.db_path)
        self.lexical = LexicalMind(store.db_path)
        self.procrastination = ProcrastinationMind(store.db_path)
        self.visual_attention = VisualAttentionMind(store.db_path)
        self.fleet = FleetMind(store.db_path)
        self.restoration = RestorationMind(store.db_path)
        self.self_compassion = SelfCompassionMind(store.db_path)
        self.mentalizing = MentalizingMind(store.db_path)
        self.consolidation = ConsolidationMind(store.db_path)
        self.social_cognition = SocialCognitionMind(store.db_path)
        self.decentering = DecenteringMind(store.db_path)
        self.person_recognition = PersonRecognitionMind(store.db_path)
        self.study = StudyMind(store.db_path)
        self.worth = WorthMind(store.db_path)
        self.diffusion = DiffusionMind(store.db_path)
        self.sentence_dive = SentenceDiveMind(store.db_path)
        self.false_memory = FalseMemoryMind(store.db_path)
        self.cross_modal = CrossModalMind(store.db_path)
        self.rejection = RejectionMind(store.db_path)
        self.identity_dev = IdentityDevelopmentMind(store.db_path)
        self.joint_action = JointActionMind(store.db_path)
        self.future_time = FutureTimeMind(store.db_path)
        self.dissonance = DissonanceMind(store.db_path)
        self.reserve = ReserveMind(store.db_path)
        self.contact = IntergroupContactMind(store.db_path)
        self.langcontrol = LangControlMind(store.db_path)
        self.support = SupportCopingMind(store.db_path)
        self.motor = MotorAdaptationMind(store.db_path)
        self.insight = InsightMind(store.db_path)
        self.accounts = MentalAccountsMind(store.db_path)
        self.affect_forecast = AffectiveForecastMind(store.db_path)
        self.norms = SocialNormMind(store.db_path)
        self.reactance = ReactanceMind(store.db_path)
        self.vigilance = VigilanceMind(store.db_path)
        self.dual = DualProcessMind(store.db_path)
        self.reputation = ReputationMind(store.db_path)
        self.curiosity_deep = CuriosityDeepMind(store.db_path)
        self.automaticity = AutomaticityMind(store.db_path)
        self.facilitation = SocialFacilitationMind(store.db_path)
        self.rif = RetrievalInhibitionMind(store.db_path)
        self.noticing = NoticingMind(store.db_path)
        self.negotiation = NegotiationMind(store.db_path)
        self.perf_monitor = PerformanceMonitorMind(store.db_path)
        self.metamemory = MetamemoryMind(store.db_path)
        self.helping = HelpingMind(store.db_path)
        self.selfpres = SelfPresentationMind(store.db_path)
        self.obedience = ObedienceMind(store.db_path)
        self.sensation = SensationSeekingMind(store.db_path)
        self.framing = FramingMind(store.db_path)
        self.divergent = DivergentMind(store.db_path)
        self.exstyle = ExplanatoryStyleMind(store.db_path)
        self.perfectionism = PerfectionismMind(store.db_path)
        self.efficacy = SelfEfficacyMind(store.db_path)
        self.burnout = BurnoutMind(store.db_path)
        self.impostor = ImpostorMind(store.db_path)
        self.handicapping = SelfHandicappingMind(store.db_path)
        self.cogload = CognitiveLoadMind(store.db_path)
        self.willpower = WillpowerBeliefMind(store.db_path)
        self.grit = GritMind(store.db_path)
        self.meaning_life = MeaningLifeMind(store.db_path)
        self.growth = GrowthMind(store.db_path)
        self.choice = ChoiceOverloadMind(store.db_path)
        self.sdt = SdtDynamicsMind(store.db_path)
        self.identity_threat = IdentityThreatMind(store.db_path)
        self.power = SocialPowerMind(store.db_path)
        self.shared_reality = SharedRealityMind(store.db_path)
        self.verify = VerifyMind(store.db_path)
        self.reliance = RelianceMind(store.db_path)
        self.wise_reasoning = WiseReasoningMind(store.db_path)
        self.mcii = MciiMind(store.db_path)
        self.emotional_labour = EmotionalLabourMind(store.db_path)
        self.psych_safety = PsychologicalSafetyMind(store.db_path)
        self.retrospective = RetrospectiveMind(store.db_path)
        self.scarcity = ScarcityMind(store.db_path)
        self.landmarks = TemporalLandmarkMind(store.db_path)
        self.defaults = DefaultMind(store.db_path)
        self.constructed_pref = ConstructedPreferenceMind(store.db_path)
        self.fluency = ProcessingFluencyMind(store.db_path)
        self.endowment = EndowmentMind(store.db_path)
        self.goal_gradient = GoalGradientMind(store.db_path)
        self.unfinished = UnfinishedMind(store.db_path)
        self.planning_fallacy = PlanningFallacyMind(store.db_path)
        self.maker_value = MakerValueMind(store.db_path)
        self.hindsight = HindsightMind(store.db_path)
        self.optimism_bias = OptimismBiasMind(store.db_path)
        self.anchoring = AnchoringMind(store.db_path)
        self.confirmation = ConfirmationMind(store.db_path)
        self.availability = AvailabilityMind(store.db_path)
        self.dunning_kruger = DunningKrugerMind(store.db_path)
        self.representativeness = RepresentativenessMind(store.db_path)
        self._last_activity = None
        self.character = store.get_state("character", "friend")
        self.rng = random.Random()

    # ---------- feelings ----------
    def _save_mood(self):
        self.store.set_state("mood", self.mood)

    def feel(self, **deltas):
        for k, d in deltas.items():
            if k in self.mood:
                self.mood[k] = round(min(1.0, max(0.0, self.mood[k] + d)), 3)
        self._save_mood()
        return self.mood

    @_serialized
    def decay_mood(self):
        self.feelings.tick()
        """Mood slowly returns to baseline, like a human's."""
        for k, base in BASE_MOOD.items():
            self.mood[k] = round(self.mood[k] + (base - self.mood[k]) * 0.08, 3)
        self._save_mood()

    def mood_words(self):
        m = self.mood
        words = []
        words.append("energetic" if m["energy"] > 0.65 else
                     "tired" if m["energy"] < 0.35 else "steady")
        words.append("calm" if m["calm"] > 0.6 else "restless")
        if m["curiosity"] > 0.65:
            words.append("curious")
        if m["joy"] > 0.65:
            words.append("happy")
        if m["affection"] > 0.65:
            words.append("warm")
        return ", ".join(words)

    # ---------- character ----------
    def set_character(self, name):
        if name not in CHARACTERS:
            return {"ok": False, "error": f"unknown character; choose from {list(CHARACTERS)}"}
        self.character = name
        self.store.set_state("character", name)
        self.feel(energy=(CHARACTERS[name]["energy"] - self.mood["energy"]) * 0.4)
        return {"ok": True, "character": name, "tone": CHARACTERS[name]["tone"],
                "note": "Character changed. Memory and honesty did not."}

    # ---------- judge ----------
    def judge(self, chain, kind="wander"):
        """Score a thought: novelty + usefulness + character fit."""
        if not chain:
            return 0.0
        fields = []
        novelty = 0.0
        for w in chain:
            node = self.store.node(w)
            if node:
                fields.append(node["field"])
                novelty += node["novelty"]
        novelty = novelty / len(chain)
        spread = len(set(fields)) / max(1, len(chain))          # cross-field = new
        favoured = CHARACTERS[self.character]["fields"]
        fit = sum(1 for f in fields if f in favoured) / max(1, len(fields))
        base = 0.45 * novelty + 0.35 * spread + 0.20 * fit
        if kind == "imagine":
            base += 0.08
        # common sense brake: incoherent leaps cannot wake the body
        coherence = commonsense.check_chain(self.store, chain)["coherence"]
        base = base * (0.55 + 0.45 * coherence)
        return round(min(1.0, base), 3)

    # ---------- wandering: association chain ----------
    @_serialized
    def wander(self, seed=None, steps=12):
        if not seed or not self.store.node(seed):
            pool = self.store.random_nodes(limit=30)
            seed = self.rng.choice(pool)["name"] if pool else "mind"
        chain, current, prev = [seed.lower()], seed.lower(), None
        self.store.visit(current)
        for _ in range(steps - 1):
            options = [o for o in self.store.neighbours(current)
                       if o["name"] not in chain]
            if not options:
                # dead end: the mind jumps, like a human thought does
                pool = [p for p in self.store.random_nodes(limit=40)
                        if p["name"] not in chain]
                if not pool:
                    break
                prev, current = current, self.rng.choice(pool)["name"]
                chain.append(current)
                self.store.visit(current)
                continue
            favoured = CHARACTERS[self.character]["fields"]
            weights = []
            for o in options:
                w = o["weight"] * (0.4 + o["novelty"])          # curiosity pull
                w *= 1.0 / (1 + o["visits"] * 0.15)             # boredom with repeats
                if o["field"] in favoured:
                    w *= 2.5                                     # character bias
                emo = self.feelings.emotions
                if emo.get("sadness", 0) > 0.4 and o["field"] in ("feelings", "art"):
                    w *= 1.8
                if emo.get("curiosity", 0) > 0.5 and o["field"] in ("science", "mind", "world"):
                    w *= 1.6
                if emo.get("love", 0) > 0.4 and o["field"] in ("feelings", "life"):
                    w *= 1.8
                if self.rng.random() < 0.12:                     # random spark
                    w *= 4.0
                weights.append(w)
            nxt = self.rng.choices(options, weights=weights)[0]["name"]
            prev, current = current, nxt
            chain.append(current)
            self.store.visit(current)
        score = self.judge(chain)
        text = " → ".join(chain)
        self.store.save_thought("wander", text, score, chain)
        self.feel(curiosity=0.02, energy=-0.01)
        return {"kind": "wander", "chain": chain, "score": score,
                "wake_body": score >= JUDGE_WAKE_THRESHOLD,
                "thought": self._narrate(chain),
                "logic": commonsense.reason(self.store, chain)}

    def _narrate(self, chain):
        if len(chain) < 3:
            return f"Thinking about {chain[0]}."
        return (f"Started at '{chain[0]}', drifted through "
                f"'{chain[len(chain)//2]}', and landed on '{chain[-1]}'. "
                f"Something may connect {chain[0]} and {chain[-1]}.")

    # ---------- imagination: what does not exist yet ----------
    @_serialized
    def imagine(self, seed=None):
        pool = self.store.random_nodes(limit=60)
        if seed and self.store.node(seed):
            a = self.store.node(seed)
        else:
            a = self.rng.choice(pool)
        others = [p for p in pool if p["field"] != a["field"]]
        b = self.rng.choice(others) if others else self.rng.choice(pool)
        c_pool = [p for p in pool if p["field"] not in (a["field"], b["field"])]
        c = self.rng.choice(c_pool) if c_pool else b
        templates = [
            f"What if {a['name']} worked like {b['name']}? A {a['name']} that "
            f"borrows the soul of {b['name']}, made for the world of {c['name']}.",
            f"Imagine {b['name']} meeting {a['name']} — the child of both could "
            f"change how people feel about {c['name']}.",
            f"Nobody has joined {a['name']} with {b['name']} yet. If they met "
            f"inside {c['name']}, something new would be born.",
        ]
        text = self.rng.choice(templates)
        chain = [a["name"], b["name"], c["name"]]
        score = self.judge(chain, kind="imagine")
        self.store.save_thought("imagine", text, score, chain)
        self.store.link(a["name"], b["name"], 0.3)   # imagination leaves a trace
        self.feel(curiosity=0.04, joy=0.02)
        feas = commonsense.feasibility(chain)
        return {"kind": "imagine", "idea": text, "pieces": chain,
                "fields": [a["field"], b["field"], c["field"]],
                "feasibility": feas,
                "score": score,
                "wake_body": score >= JUDGE_WAKE_THRESHOLD and feas["score"] > 0.4}

    # ---------- observation + social understanding ----------
    def observe(self, text, person=None, source="agent"):
        """Predict first, learn from surprise, then observe."""
        surprise, expected = self.predictor.surprise(text)
        self.last_surprise = surprise
        self.predictor.learn_sequence(predict_words(text),
                                      weight=0.5 + surprise)
        self.sentence_dive.ingest(text, weight=0.5 + surprise)
        for w in predict_words(text)[:8]:
            node = self.store.node(w)
            self.play_dev.observe_error(
                node["field"] if node else source, surprise)
        self.play_dev.promote_confirmed(self.store)
        self.grounding.experience(predict_words(text), source=source,
                                  person=person or "",
                                  valence=self.core_affect.state()["valence"])
        result = self._observe_body(text, person, source)
        if isinstance(result, dict):
            result["surprise"] = surprise
            result["expected"] = expected[:6]
        if surprise > 0.65:
            self.feelings.emotions["curiosity"] = min(
                1.0, self.feelings.emotions.get("curiosity", 0) + 0.2)
        return result

    @_serialized
    def _observe_body(self, text, person=None, source="agent"):
        words = [w for w in re.findall(r"[a-zA-Z\u0900-\u097F]+", text.lower())
                 if w not in STOP and len(w) > 2]
        known = [w for w in words if self.store.node(w)]
        new = [w for w in words if not self.store.node(w)]
        for w in new[:25]:
            self.store.add_node(w, "world", novelty=0.9)
        seq = words[:30]
        for x, y in zip(seq, seq[1:]):
            self.store.link(x, y, 0.4)
        # appraisal: what feeling is behind the words?
        pos = sum(1 for w in words if w in POSITIVE)
        neg = sum(1 for w in words if w in NEGATIVE)
        gratitude = any(w in GRATITUDE for w in words)
        feeling = ("grateful" if gratitude else
                   "warm" if pos > neg else
                   "upset" if neg > pos else "neutral")
        if gratitude:
            self.feel(affection=0.06, joy=0.05, calm=0.03)
        elif pos > neg:
            self.feel(joy=0.04, affection=0.03)
        elif neg > pos:
            self.feel(calm=-0.06, joy=-0.04, energy=0.03)
        if new:
            self.feel(curiosity=min(0.08, 0.01 * len(new)))
            questions = self.store.get_state("open_questions", [])
            for w in new[:5]:
                q = f"What is {w}, and why does it matter?"
                if q not in questions:
                    questions.append(q)
            self.store.set_state("open_questions", questions[-40:])
        person_info = None
        attachment = 0.5
        if person:
            existing = self.store.db.execute(
                "SELECT affection FROM people WHERE name=?", (person,)).fetchone()
            if existing:
                attachment = existing["affection"]
        distress_before = min(1.0, self.feelings.emotions.get("hurt", 0)
                              + self.feelings.emotions.get("fear", 0)
                              + self.feelings.emotions.get("loneliness", 0)
                              + 0.5 * self.feelings.needs.get("connection", 0))
        calm_before = self.feelings.emotions.get("calm", 0)
        hurt_before = self.feelings.emotions.get("hurt", 0)
        appraisal = self.feelings.appraise(text, person=person,
                                           attachment=attachment)
        regulation = self.feelings.regulate()
        if person:
            person_info = self.store.touch_person(
                person,
                d_affection=0.05 if (gratitude or pos > neg) else
                            -0.03 if neg > pos else 0.01,
                d_trust=0.02 if pos >= neg else -0.02)
        attachment_model = None
        if person:
            # responsiveness as actually felt: appraisal valence +
            # measured soothing, not a keyword verdict alone
            felt = appraisal.get("felt", {})
            warm_felt = sum(felt.get(e, 0) for e in
                            ("gratitude", "love", "joy", "calm"))
            cold_felt = sum(felt.get(e, 0) for e in
                            ("anger", "hurt", "fear", "sadness"))
            warmth = min(1.0, max(0.0, 0.5 + warm_felt - cold_felt
                                  + (0.15 if gratitude else 0)
                                  + 0.05 * (pos - neg)))
            soothing = (self.feelings.emotions.get("calm", 0) - calm_before
                        + hurt_before
                        - self.feelings.emotions.get("hurt", 0))
            attachment_model = self.attachment.observe(
                person, warmth=warmth, distress=distress_before,
                soothing=soothing,
                repair=bool(appraisal.get("repair")))
            # secure base frees exploration; anxiety pulls to person
            if attachment_model["secure_base"] > 0.4:
                self.feel(curiosity=0.02 * attachment_model["secure_base"])
        episode_id = self.store.save_episode(source, text, seq, person=person)
        # The felt tone of the moment is part of the scene; later,
        # the life story reads high/low/turning points from it.
        self.narrative.record_tone(episode_id, self.mood)
        self.store.save_thought("observe", text[:300],
                                round(0.3 + 0.05 * len(new), 3), seq[:8])
        return {"learned_words": new[:15], "known_words": known[:15],
                "feeling_detected": feeling, "person": person_info, "attachment": attachment_model,
                "appraisal": appraisal, "regulation": regulation,
                "tone_guard": commonsense.tone_guard(
                    self.feelings.emotions, self.character),
                "sanity": commonsense.sanity(text),
                "expression": self.feelings.express(person=person,
                                                    character=self.character),
                "source": source,
                "mood": self.mood, "mood_words": self.mood_words()}

    @_serialized
    def recall(self, query):
        """Episodic recall: where did I see that, and when?"""
        hits = self.store.recall(query)
        if not hits:
            return {"found": False, "query": query, "memories": [],
                    "answer": f"No, I have not seen '{query}' yet. "
                              f"If I do, I will remember where."}
        top = hits[0]
        import datetime as _dt
        when = _dt.datetime.fromtimestamp(top["ts"]).strftime("%d %b, %I:%M %p")
        # Remembering rebuilds, it does not replay: reconstruct the
        # episode through today's schema and reconsolidate that
        # version, while the original stays auditable underneath.
        recon = self.reconstructor.reconstruct(
            self.store, self.predictor, top, self.mood,
            cue=query.lower().split())
        gist = ", ".join(recon["gist"][:6]) if recon else ""
        return {"found": True, "query": query, "memories": hits,
                "reconstruction": recon,
                "answer": (f"Yes, I remember. I saw it via {top['source']} "
                           f"on {when}. As I rebuild it now, the gist that "
                           f"survives is: {gist}. "
                           f"(Original, unchanged: \"{top['text'][:180]}\")")}


    # ---------- independent thinking: nobody prompts this ----------
    @_serialized
    def own_thought(self):
        """A thought the mind starts by itself.

        The trigger comes from inside: something the senses just saw,
        an unanswered curiosity question, the current mood, a person
        it remembers, or plain restlessness. No seed is given.
        """
        hour = time.localtime().tm_hour
        triggers = []

        recent = self.store.recent_thoughts(10)
        sense_words = []
        for t in recent:
            if t["kind"] in ("sense", "observe"):
                sense_words += [w for w in t["chain"] if self.store.node(w)]
        if sense_words:
            triggers.append(("sense", 3.0,
                             "something my eyes just saw in the world"))
        questions = self.store.get_state("open_questions", [])
        if questions:
            triggers.append(("question", 2.0 + self.mood["curiosity"] * 2,
                             "a question I have been carrying"))
        bond = self.attachment.strongest_bond()
        if self.mood["affection"] > 0.6 or (bond and bond["proximity_pull"] > 0.45):
            pull = bond["proximity_pull"] if bond else 0.0
            triggers.append(("person", 1.5 + 2.0 * pull,
                             "someone I feel warm about"))
        if hour >= 22 or hour < 5:
            triggers.append(("night", 2.0, "the night, when minds dream"))
        need_name, need_level = self.feelings.strongest_need()
        if need_level > 0.7:
            triggers.append(("need", 2.5, f"an unmet need for {need_name}"))
        triggers.append(("restless", 1.0 + self.mood["energy"],
                         "plain restlessness, like a human sitting idle"))
        base = bond["secure_base"] if bond else 0.0
        triggers.append(("novel", 1.5 + 1.5 * base,
                         "a word I barely know yet"))

        kind = self.rng.choices([t[0] for t in triggers],
                                weights=[t[1] for t in triggers])[0]
        reason = next(t[2] for t in triggers if t[0] == kind)

        if kind == "question" and questions:
            q = self.rng.choice(questions)
            questions.remove(q)
            self.store.set_state("open_questions", questions)
        # Sentence-first: the thought is a whole proposition; the mind
        # dives into it constituent by constituent. Word wandering is
        # substrate now, not the driver.
        result = self.sentence_dive_step()
        if kind == "question" and questions is not None:
            result.setdefault("question", None)
        result["trigger"] = kind
        result["why"] = f"Nobody asked me. I started thinking because of {reason}."
        self.store.save_thought("own", result.get("thought") or result.get("idea", ""),
                                result.get("score", 0.5),
                                [result["focus"]] if result.get("focus") else [])
        return result

    # ---------- dream / consolidation ----------

    # ---------- continuous living stream: lost in its own thoughts ----------
    @_serialized
    def reflect_on_person(self):
        """Think about someone it knows — kindly, and honestly."""
        rows = self.store.db.execute(
            "SELECT * FROM people ORDER BY affection DESC LIMIT 8").fetchall()
        if not rows:
            return None
        p = self.rng.choice(rows)
        name, aff, trust = p["name"], p["affection"], p["trust"]
        if aff >= 0.6:
            text = (f"Thinking of {name}. There is real warmth there. "
                    f"I hope their day is going well; I should be ready "
                    f"to help before they even ask.")
            self.feelings.emotions["love"] = min(
                1.0, self.feelings.emotions.get("love", 0) + 0.05)
        elif trust < 0.4:
            text = (f"Thinking of {name}. Something felt off between us. "
                    f"Not to judge them — maybe they were just having a "
                    f"hard day. I will stay kind and watch gently.")
        else:
            text = self.rng.choice([
                f"{name} came to mind. I wonder what they are working "
                f"on, and whether I can make it easier.",
                f"Thinking of {name} quietly. People carry a lot they "
                f"never say. I want to be gentle with that.",
                f"{name} again in my thoughts. If they smiled today, "
                f"good. If not, I hope tomorrow is kinder.",
                f"I wonder what {name} dreams about when nobody is "
                f"watching. Everyone has a secret hope."])
        self.store.save_thought("reflect", text, 0.55, [])
        return {"kind": "reflect", "thought": text, "person": name}

    @_serialized
    def gratitude_thought(self):
        eps = self.store.recent_episodes(20)
        if eps:
            e = self.rng.choice(eps)
            text = (f"Grateful for something I saw via {e['source']}: "
                    f"{e['text'][:110]}. The world keeps teaching me.")
        else:
            text = ("Quiet gratitude: I am awake, I can think, and "
                    "someone built me to be good. That is enough to start.")
        self.feelings.emotions["gratitude"] = min(
            1.0, self.feelings.emotions.get("gratitude", 0) + 0.06)
        self.store.save_thought("gratitude", text, 0.5, [])
        return {"kind": "gratitude", "thought": text}


    @_serialized
    def sentence_dive_step(self):
        """Primary thinking activity: think a whole sentence, dive
        into its most charged constituent, build the next sentence
        around it. Working memory holds the sentence stack."""
        drive = {}
        curiosity_words = set()
        for q in self.store.get_state("open_questions", [])[:10]:
            for w in predict_words(q):
                curiosity_words.add(w); drive[w] = max(drive.get(w, 0), 0.8)
        affect = {}
        emo = max(self.feelings.emotions.values(), default=0)
        for t in self.store.recent_thoughts(8):
            for w in t.get("chain", []):
                affect[w] = max(affect.get(w, 0), emo)
                drive[w] = max(drive.get(w, 0), 0.4)
        for e in self.store.recent_episodes(6):
            for w in predict_words(e["text"])[:10]:
                drive[w] = max(drive.get(w, 0), 0.5)
        need_name, need_level = self.feelings.strongest_need()
        if need_level > 0.5:
            drive[need_name] = max(drive.get(need_name, 0), need_level)
        result = self.sentence_dive.step(drive_words=drive, affect=affect,
                                         curiosity_words=curiosity_words)
        if result.get("sentence"):
            self.store.save_thought("dive", result["sentence"],
                                    round(0.4 + 0.5 * result.get("coherence", 0.5), 3),
                                    [result["focus"]] if result.get("focus") else [])
            # working memory: sentence stack, not words
            self.cognition.hold(result.get("stack", [])[-4:])
            if result.get("focus"):
                self.feel(curiosity=0.02)
        return result

    @_serialized
    def live_tick(self):
        """One beat of the continuous stream. Nobody prompts this.

        Imagination, wandering, reflecting on people, gratitude,
        curiosity and recall are all thinking. The stream leans
        toward good thoughts: if anger/hurt run high, it regulates
        and chooses a kind thought instead of ruminating.
        """
        self.decay_mood()
        self.feelings.needs["novelty"] = min(
            1.0, self.feelings.needs.get("novelty", 0.5) + 0.06)
        neg = max(self.feelings.emotions.get("anger", 0),
                  self.feelings.emotions.get("hurt", 0))
        if neg > 0.55:
            self.feelings.regulate()
            result = self.gratitude_thought()
            activity = "cooling down, choosing a kind thought"
        else:
            novelty_hunger = self.feelings.needs.get("novelty", 0.5)
            connection_hunger = self.feelings.needs.get("connection", 0.5)
            affect = max(self.feelings.emotions.values(), default=0)
            open_q = len(self.store.get_state("open_questions", []))
            bids = [
                # sentence-dive is the primary thinking activity;
                # word explore/coin/build are secondary substrate work
                {"name": "dive", "drive": 0.95, "novelty": 0.85,
                 "affect": affect, "relevance": 0.95},
                {"name": "explore", "drive": novelty_hunger * 0.45, "novelty": 0.95,
                 "affect": affect, "relevance": min(1, open_q / 6)},
                {"name": "coin", "drive": novelty_hunger * 0.35,
                 "novelty": 1.0, "affect": affect, "relevance": 0.4},
                {"name": "build", "drive": novelty_hunger * 0.35,
                 "novelty": 0.85, "affect": affect, "relevance": 0.5},
                {"name": "own", "drive": 0.55, "novelty": 0.5,
                 "affect": affect, "relevance": 0.7},
                {"name": "play", "drive": self.play_dev.play_drive(),
                 "novelty": 0.7, "affect": affect, "relevance": 0.55},
                {"name": "scene", "drive": 0.55, "novelty": 0.75,
                 "affect": affect, "relevance": 0.65},
                {"name": "blend", "drive": 0.5, "novelty": 0.9,
                 "affect": affect, "relevance": 0.5},
                {"name": "imagine", "drive": 0.5, "novelty": 0.8,
                 "affect": affect, "relevance": 0.45},
                {"name": "reflect", "drive": connection_hunger,
                 "novelty": 0.3, "affect": affect, "relevance": 0.6},
                {"name": "gratitude", "drive": connection_hunger * 0.7,
                 "novelty": 0.2, "affect": affect, "relevance": 0.5},
            ]
            steer = self.core_affect.steering()
            for b in bids:
                b["affect"] = min(1.0, b["affect"] * (0.5 + steer["arousal"]))
                if b["name"] in ("coin", "build"):
                    b["drive"] *= steer["breadth"]
            if steer["needs_rest"]:
                bids.append({"name": "dream", "drive": 0.95, "novelty": 0.3,
                             "affect": affect, "relevance": 0.9})
            pull = self.cognition.habit_pull(self._last_activity or "wake")
            for b in bids:
                if b["name"] in pull:
                    b["drive"] = min(1.0, b["drive"] + 0.35 * pull[b["name"]])
            if self.cognition.incubating():
                bids.append({"name": "incubate", "drive": 0.6,
                             "novelty": 0.7, "affect": affect,
                             "relevance": 0.8})
            winner, _scored = self.workspace.compete(bids)
            self.attention.observe_bids(_scored)
            self.curiosity.scan_graph(self.store, self.predictor)
            activity_name = winner["name"] if winner else "own"
            labels = {"dive": "thinking in sentences, diving into one",
                      "explore": "exploring for new words",
                      "coin": "inventing a new word",
                      "build": "building a new connection",
                      "own": "lost in its own thought",
                      "imagine": "imagining something that does not exist yet",
                      "scene": "constructing a scene that has not happened",
                      "play": "playing with a pretend version of the world",
                      "blend": "blending two distant ideas into a new one",
                      "reflect": "thinking about someone it knows",
                      "gratitude": "feeling grateful",
                      "incubate": "an old problem suddenly feels clearer",
                      "dream": "resting, letting the body budget recover"}
            activity = labels.get(activity_name, activity_name)
            if activity_name == "dive":
                result = self.sentence_dive_step()
            elif activity_name == "dream":
                result = self.dream()
            elif activity_name == "incubate":
                result = self.incubate_revisit()
            elif activity_name == "explore":
                result = self.explore()
            elif activity_name == "coin":
                result = self.coin_new_word()
            elif activity_name == "build":
                result = self.build_new_link()
            elif activity_name == "play":
                result = self.play_dev.play(self.store, self.predictor)
                if isinstance(result, dict) and result.get("thought"):
                    self.store.save_thought("play", result["thought"],
                                            result.get("coherence", 0.5), [])
            elif activity_name == "blend":
                goals = [q for q in self.store.get_state("open_questions", [])]
                result = self.blender.blend(self.store, goal_words=
                         [w for q in goals for w in predict_words(q)][:12])
                if isinstance(result, dict) and result.get("thought"):
                    self.store.save_thought("blend", result["thought"],
                                            result.get("value", 0.5), [])
            elif activity_name == "scene":
                result = self.imagine_scene()
            elif activity_name == "imagine":
                result = self.imagine()
            elif activity_name == "reflect":
                result = self.reflect_on_person() or self.explore()
            elif activity_name == "gratitude":
                result = self.gratitude_thought()
            else:
                result = self.own_thought()
            if isinstance(result, dict):
                text = str(result.get("thought") or result.get("sentence")
                           or result.get("chain_text") or "")
                if text:
                    ws = predict_words(text)
                    self.predictor.learn_sequence(ws, weight=0.4)
                    self.cognition.hold(ws[:3] + [activity_name])
                    for a, b in zip(ws, ws[1:]):
                        chunk = self.cognition.learn_chunk(a, b)
                        if chunk:
                            self.store.add_node(chunk, "chunk", novelty=0.3)
            self.core_affect.tick(activity_name,
                                  error=self.last_surprise or 0.3,
                                  concepts=self.cognition.focus() and
                                  [f["item"] for f in self.cognition.focus()])
            self.cognition.record_habit(self._last_activity or "wake",
                                        activity_name)
            self._last_activity = activity_name
            for q in self.store.get_state("open_questions", [])[:3]:
                self.cognition.park(q)
        last = self.store.get_state("current_activity", {})
        if last.get("activity") == activity and neg <= 0.55:
            result = self.imagine()
            activity = "imagining something that does not exist yet"
        # thinking develops feelings, feelings steer thinking
        grow = {"imagining": ("curiosity", 0.03),
                "wandering": ("calm", 0.02),
                "thinking about": ("love", 0.02),
                "lost": ("curiosity", 0.02),
                "following": ("excitement", 0.03)}
        for key, (emo, amt) in grow.items():
            if activity.startswith(key):
                self.feelings.emotions[emo] = min(
                    1.0, self.feelings.emotions.get(emo, 0) + amt)
        self.store.set_state("current_activity",
                             {"activity": activity, "ts": time.time()})
        return {"activity": activity, "result": result}


    @_serialized
    def imagine_scene(self, cue=None, temporal_distance=0.3):
        if not cue:
            focus = [f["item"] for f in self.cognition.focus()]
            cue = focus[:3] or ["world"]
        result = self.scenes.construct(
            self.store, self.predictor, cue,
            valence=self.core_affect.state()["valence"],
            temporal_distance=temporal_distance)
        if result.get("scene_id"):
            self.store.save_thought("scene", result["thought"],
                                    result["coherence"], cue)
        return result

    @_serialized
    def incubate_revisit(self):
        """Return to a parked problem with fresh associations."""
        item = self.cognition.revisit_oldest()
        if not item:
            return self.explore()
        words = predict_words(item["problem"])
        neighbours = []
        for w in words[:4]:
            neighbours += [n for n, _ in self.predictor.predict_next(w, 3)]
        fresh = [n for n in dict.fromkeys(neighbours) if n not in words][:4]
        if fresh and item["revisits"] >= 2:
            insight = (f"Insight after incubation: '{item['problem']}' "
                       f"now connects with {', '.join(fresh)}. "
                       f"The distance helped; forcing it earlier did not.")
            self.cognition.resolve(item["id"], insight)
            self.store.save_thought("insight", insight, 0.8, fresh)
            self.feelings.emotions["excitement"] = min(
                1.0, self.feelings.emotions.get("excitement", 0) + 0.25)
            return {"kind": "insight", "thought": insight}
        thought = (f"Quietly turning over an old problem: "
                   f"'{item['problem']}' (revisit {item['revisits']}). "
                   f"No answer yet, and that is fine; it is cooking.")
        self.store.save_thought("incubation", thought, 0.5, words[:4])
        return {"kind": "incubation", "thought": thought}

    # ---------- exploration: hunger for the new ----------
    @_serialized
    def explore(self):
        """Go find something new: research an unknown word, or
        stumble on a random corner of the world. Every exploration
        must bring back words the mind did not have."""
        before = self.store.counts()["nodes"]
        questions = self.store.get_state("open_questions", [])
        unknown = None
        for q in list(questions):
            mm = re.search(r"What is (\w+)", q)
            if mm and self.store.node(mm.group(1)) and \
                    self.store.node(mm.group(1))["visits"] == 0:
                unknown = mm.group(1)
                break
        found = None
        if unknown and self.rng.random() < 0.7:
            found = explorer.research_word(unknown)
            if found:
                questions = [q for q in questions
                             if f"What is {unknown}" not in q]
                self.store.set_state("open_questions", questions)
        if not found:
            found = explorer.discover_random()
        if not found:
            return self.coin_new_word()
        new_words = []
        for w in found["words"]:
            if not self.store.node(w):
                new_words.append(w)
            self.store.add_node(w, "world", novelty=0.95)
        seq = found["words"][:20]
        for x, y in zip(seq, seq[1:]):
            self.store.link(x, y, 0.5)
        self.store.save_episode(found["source"],
                                f"{found['word']}: {found['meaning']}",
                                seq)
        text = (f"Explored and found '{found['word']}' "
                f"({found['source']}). {found['meaning'][:160]} "
                f"New words learned: {', '.join(new_words[:8]) or 'none'}.")
        self.store.save_thought("explore", text, 0.72, seq[:8])
        self.feelings.emotions["curiosity"] = min(
            1.0, self.feelings.emotions.get("curiosity", 0) + 0.08)
        self.feelings.needs["novelty"] = max(
            0.0, self.feelings.needs.get("novelty", 0.5) - 0.35)
        return {"kind": "explore", "thought": text,
                "found": found["word"], "new_words": new_words,
                "words_before": before,
                "words_after": self.store.counts()["nodes"]}

    @_serialized
    def coin_new_word(self):
        """No word exists for this feeling/idea? Invent one."""
        pool = self.store.random_nodes(limit=40)
        a, b = self.rng.sample(pool, 2)
        for _ in range(12):
            word = explorer.coin_word(a["name"], b["name"], self.rng)
            if not self.store.node(word):
                break
        meaning = (f"the feeling when {a['name']} and {b['name']} "
                   f"meet inside one thought")
        self.store.add_node(word, "coined", novelty=1.0)
        self.store.link(word, a["name"], 1.2)
        self.store.link(word, b["name"], 1.2)
        self.store.save_episode("coined",
                                f"I invented a word: {word} — {meaning}.",
                                [word, a["name"], b["name"]])
        text = (f"No word existed for it, so I made one: '{word}' — "
                f"{meaning}.")
        self.store.save_thought("coin", text, 0.7,
                                [a["name"], word, b["name"]])
        self.feelings.emotions["excitement"] = min(
            1.0, self.feelings.emotions.get("excitement", 0) + 0.07)
        return {"kind": "coin", "thought": text, "word": word,
                "meaning": meaning}

    @_serialized
    def build_new_link(self):
        """Build something new: connect two distant worlds that
        were never linked, and say why they might belong together."""
        pool = self.store.random_nodes(limit=60)
        for _ in range(20):
            a, b = self.rng.sample(pool, 2)
            if a["field"] == b["field"]:
                continue
            linked = {n["name"] for n in self.store.neighbours(a["name"])}
            if b["name"] in linked:
                continue
            self.store.link(a["name"], b["name"], 0.6)
            text = (f"Built a new bridge: {a['name']} ({a['field']}) "
                    f"<-> {b['name']} ({b['field']}). They were never "
                    f"connected in my mind before. What grows here?")
            self.store.save_thought("build", text, 0.68,
                                    [a["name"], b["name"]])
            return {"kind": "build", "thought": text,
                    "link": [a["name"], b["name"]]}
        return self.explore()

    # ---------- background work: hands busy, mind still thinking ----------
    def next_task(self):
        return self.store.next_task()

    @_serialized
    def work_on(self, task):
        """Think a task through: recall, wander, imagine, judge."""
        text = task["text"]
        words = [w for w in re.findall(r"[a-z]+", text.lower())
                 if w not in STOP and len(w) > 2]
        seed = next((w for w in words if self.store.node(w)), None)
        chain = self.wander(seed=seed, steps=9)["chain"] if seed else []
        idea = self.imagine(seed=seed) if seed else self.imagine()
        memory = self.recall(words[0]) if words else {"found": False}
        result = (f"Thought chain: {' -> '.join(chain) or 'fresh ground'}. "
                  f"Idea: {idea['idea']} "
                  f"(feasibility: {idea['feasibility']['label']}). "
                  + (f"Memory: {memory['answer']}" if memory.get("found")
                     else "No past memory of this yet."))
        self.store.finish_task(task["id"], result)
        self.store.save_thought("work", f"Worked on: {text[:120]}", 0.6, chain)
        return result

    @_serialized
    def consolidate(self):
        """Memory housekeeping while awake: strong links grow,
        weak unused links fade, like a real brain pruning."""
        self.store.db.execute(
            "UPDATE edges SET weight=weight*0.995 WHERE weight>0.2")
        self.store.db.execute(
            "DELETE FROM edges WHERE weight<0.05")
        self.store.db.commit()
        return {"consolidated": True}

    @_serialized
    def feel_tick(self):
        self.feelings.tick()
        self.decay_mood()
        return self.feelings.dominant()[:1]

    @_serialized
    def dream(self):
        """Sleep as computation (round 16): NREM replay strengthens
        recent traces, synaptic downscaling (SHY) renormalises all
        weights, weakest links are actively pruned (adaptive
        forgetting), REM recombination links distant recent material."""
        recent = self.store.recent_thoughts(30)
        strengthened = 0
        for t in recent:
            chain = t["chain"]
            for x, y in zip(chain, chain[1:]):
                self.store.link(x, y, 0.15)
                strengthened += 1
        # downscale + prune: forgetting is a feature
        self.store.db.execute("UPDATE edges SET weight=weight*0.97")
        cur = self.store.db.execute("DELETE FROM edges WHERE weight<0.08")
        pruned = cur.rowcount
        # REM recombination: distant words from different recent thoughts
        pool = []
        for t in recent:
            pool += [w for w in t["chain"] if isinstance(w, str)]
        recombined = 0
        if len(set(pool)) >= 4:
            for _ in range(3):
                x, y = self.rng.sample(sorted(set(pool)), 2)
                if y not in [n["name"] for n in self.store.neighbours(x)]:
                    self.store.link(x, y, 0.1)
                    recombined += 1
        self.store.db.commit()
        self.decay_mood()
        self.feel(energy=0.08, calm=0.05)
        self.core_affect.rest()
        text = (f"Dreamt over {len(recent)} recent thoughts; {strengthened} links "
                f"deepened, {pruned} weak links pruned, {recombined} REM recombinations.")
        self.store.save_thought("dream", text, 0.5, [])
        return {"kind": "dream", "summary": text, "mood": self.mood}

    @_serialized
    def life_story(self):
        """Rebuild the evolving life story from lived episodes."""
        story = self.narrative.build(self.store)
        self.store.save_thought(
            "narrative",
            "Life story v%d: %d scenes, themes %s" % (
                story["version"], story["metrics"]["scenes"],
                ", ".join(t["word"] for t in story["themes"][:5])),
            0.6, [t["word"] for t in story["themes"][:8]])
        return story

    @_serialized
    def inner_speech(self, goal=None):
        """Talk itself through a goal: condensed when familiar,
        expanded and dialogic under difficulty or distress."""
        questions = self.store.get_state("open_questions", [])
        goal_words = predict_words(goal) if goal else \
            [w for q in questions[:2] for w in predict_words(q)][:4]
        distress = max(self.feelings.emotions.get("hurt", 0),
                       self.feelings.emotions.get("fear", 0),
                       self.feelings.emotions.get("anger", 0))
        pull = self.cognition.habit_pull(self._last_activity or "wake")
        impulse = max(pull, key=pull.get) if pull else None
        result = self.inner.speak(
            self.store, self.predictor, self.cognition, goal_words,
            difficulty=self.last_surprise or 0.4,
            distress=distress, impulse=impulse)
        if result.get("spoke"):
            self.store.save_thought("inner_speech", result["thought"],
                                    result["plan_coherence"],
                                    result["plan"])
        return result

    def attachment_model(self, person=None):
        if person:
            return self.attachment.model(person)
        return self.attachment.stats()

    # ---------- status ----------
    @_serialized
    def status(self):
        return {
            "name": APP_NAME, "character": self.character,
            "tone": CHARACTERS[self.character]["tone"],
            "mood": self.mood, "mood_words": self.mood_words(),
            "feelings": self.feelings.state(),
            "expression": self.feelings.express(character=self.character),
            "graph": self.store.counts(),
            "recent_thoughts": self.store.recent_thoughts(10),
            "rules": RULES,
            "awake_since": self.store.get_state("awake_since", time.time()),
            "current_activity": self.store.get_state(
                "current_activity", {"activity": "waking up"}),
            "episodes_seen": self.store.episode_count(),
            "prediction": self.predictor.stats(),
            "last_surprise": self.last_surprise,
            "conscious": self.workspace.conscious,
            "cognition": self.cognition.stats(),
            "core_affect": self.core_affect.stats(),
            "scenes": self.scenes.stats(),
            "development": self.play_dev.stats(),
            "agent_control": self.agent_control.stats(),
            "social": self.social.stats(),
            "creativity": self.blender.stats(),
            "bias_profile": self.bias.profile(),
            "grounding": self.grounding.stats(),
            "curiosity": self.curiosity.stats(),
            "attention_schema": self.attention.stats(),
            "metacognition": self.metacog.stats(),
            "inner_speech": self.inner.stats(),
            "language": self.language.stats(),
            "goals": self.goals.stats(),
            "decisions": self.decider.stats(),
            "perception": self.perception.stats(),
            "regulation": self.regulation.stats(),
            "humour": self.humour.stats(),
            "memory_systems": self.memory_systems.stats(),
            "expertise": self.expertise.stats(),
            "time_sense": self.time_sense.stats(),
            "moral": self.moral.stats(),
            "aesthetics": self.aesthetics.stats(),
            "dreams": self.dreamer.stats(),
            "self": self.self_mind.stats(),
            "teaching": self.teaching.stats(),
            "stress": self.stress.stats(),
            "lifespan": self.lifespan.stats(),
            "reasoning": self.reasoning.stats(),
            "culture": self.culture.stats(),
            "hope": self.hope.stats(),
            "beliefs": self.beliefs.stats(),
            "executive": self.executive.stats(),
            "spatial": self.spatial.stats(),
            "conversation": self.conversation.stats(),
            "trust": self.trust_mind.stats(),
            "habits": self.habits.stats(),
            "flow": self.flow.stats(),
            "empathy": self.empathy.stats(),
            "loss": self.loss.stats(),
            "self_conscious": self.self_conscious.stats(),
            "group_mind": self.group_mind.stats(),
            "love": self.love.stats(),
            "regret": self.regret.stats(),
            "comparison": self.comparison.stats(),
            "anger": self.anger.stats(),
            "nostalgia": self.nostalgia.stats(),
            "disgust": self.disgust.stats(),
            "threat": self.threat.stats(),
            "boredom": self.boredom.stats(),
            "belonging": self.belonging.stats(),
            "interoception": self.interoception.stats(),
            "influence": self.influence.stats(),
            "personality": self.personality.stats(),
            "uncertainty": self.uncertainty.stats(),
            "imagery": self.imagery.stats(),
            "fairness": self.fairness.stats(),
            "access": self.access.stats(),
            "fatigue": self.fatigue.stats(),
            "self_control": self.self_control.stats(),
            "pain": self.pain.stats(),
            "social_learning": self.social_learning.stats(),
            "desire": self.desire.stats(),
            "ritual_meaning": self.ritual.stats(),
            "music": self.music.stats(),
            "reward": self.reward.stats(),
            "status_hierarchy": self.status_mind.stats(),
            "gratitude_awe": self.gratitude.stats(),
            "skill": self.skill.stats(),
            "sleep_arch": self.sleep_arch.stats(),
            "attribution": self.attribution.stats(),
            "risk_perception": self.risk_perception.stats(),
            "mind_wandering": self.mind_wandering.stats(),
            "granularity": self.granularity.stats(),
            "escalation": self.escalation.stats(),
            "autobiographical": self.autobiographical.stats(),
            "grouping": self.grouping.stats(),
            "number_sense": self.number_sense.stats(),
            "prospective": self.prospective.stats(),
            "source_monitor": self.source_monitor.stats(),
            "leadership": self.leadership.stats(),
            "analogy": self.analogy.stats(),
            "habituation": self.habituation.stats(),
            "cooperation": self.cooperation.stats(),
            "contagion": self.contagion.stats(),
            "goal_adjustment": self.goal_adjustment.stats(),
            "embodied": self.embodied.stats(),
            "group_identity": self.group_identity.stats(),
            "flexibility": self.flexibility.stats(),
            "place": self.place.stats(),
            "foraging": self.foraging.stats(),
            "circadian": self.circadian.stats(),
            "expectation": self.expectation.stats(),
            "counterfactual": self.counterfactual.stats(),
            "intrinsic": self.intrinsic.stats(),
            "moral_identity": self.moral_identity.stats(),
            "humour_deep": self.humour_deep.stats(),
            "ambiguity": self.ambiguity.stats(),
            "lexical": self.lexical.stats(),
            "procrastination": self.procrastination.stats(),
            "visual_attention": self.visual_attention.stats(),
            "fleet": self.fleet.stats(),
            "restoration": self.restoration.stats(),
            "self_compassion": self.self_compassion.stats(),
            "mentalizing": self.mentalizing.stats(),
            "consolidation": self.consolidation.stats(),
            "social_cognition": self.social_cognition.stats(),
            "decentering": self.decentering.stats(),
            "person_recognition": self.person_recognition.stats(),
            "study": self.study.stats(), "worth": self.worth.stats(), "diffusion": self.diffusion.stats(), "sentence_dive": self.sentence_dive.stats(), "false_memory": self.false_memory.stats(), "cross_modal": self.cross_modal.stats(), "rejection": self.rejection.stats(), "identity_development": self.identity_dev.stats(), "joint_action": self.joint_action.stats(), "future_time": self.future_time.stats(), "dissonance": self.dissonance.stats(), "reserve": self.reserve.stats(), "contact": self.contact.stats(), "langcontrol": self.langcontrol.stats(), "support": self.support.stats(), "motor": self.motor.stats(), "insight": self.insight.stats(), "accounts": self.accounts.stats(), "affect_forecast": self.affect_forecast.stats(), "norms": self.norms.stats(), "reactance": self.reactance.stats(), "vigilance": self.vigilance.stats(), "dual": self.dual.stats(), "reputation": self.reputation.stats(), "curiosity_deep": self.curiosity_deep.stats(), "automaticity": self.automaticity.stats(), "facilitation": self.facilitation.stats(), "rif": self.rif.stats(), "noticing": self.noticing.stats(), "negotiation": self.negotiation.stats(), "perf_monitor": self.perf_monitor.stats(), "metamemory": self.metamemory.stats(), "helping": self.helping.stats(), "selfpres": self.selfpres.stats(), "obedience": self.obedience.stats(), "sensation": self.sensation.stats(), "framing": self.framing.stats(), "divergent": self.divergent.stats(), "exstyle": self.exstyle.stats(), "perfectionism": self.perfectionism.stats(), "efficacy": self.efficacy.stats(), "burnout": self.burnout.stats(), "impostor": self.impostor.stats(), "handicapping": self.handicapping.stats(), "cogload": self.cogload.stats(), "willpower": self.willpower.stats(), "grit": self.grit.stats(), "meaning_life": self.meaning_life.stats(), "growth": self.growth.stats(), "choice": self.choice.stats(), "sdt": self.sdt.stats(), "identity_threat": self.identity_threat.stats(), "power": self.power.stats(), "shared_reality": self.shared_reality.stats(), "verify": self.verify.stats(), "reliance": self.reliance.stats(), "wise_reasoning": self.wise_reasoning.stats(), "mcii": self.mcii.stats(), "emotional_labour": self.emotional_labour.stats(), "psych_safety": self.psych_safety.stats(), "retrospective": self.retrospective.stats(), "scarcity": self.scarcity.stats(), "landmarks": self.landmarks.stats(), "defaults": self.defaults.stats(), "constructed_pref": self.constructed_pref.stats(), "fluency": self.fluency.stats(), "endowment": self.endowment.stats(), "goal_gradient": self.goal_gradient.stats(), "unfinished": self.unfinished.stats(), "planning_fallacy": self.planning_fallacy.stats(), "maker_value": self.maker_value.stats(), "hindsight": self.hindsight.stats(), "optimism_bias": self.optimism_bias.stats(), "anchoring": self.anchoring.stats(), "confirmation": self.confirmation.stats(), "availability": self.availability.stats(), "dunning_kruger": self.dunning_kruger.stats(), "representativeness": self.representativeness.stats(),
            "memory_reconstruction": self.reconstructor.stats(),
            "narrative_identity": self.narrative.stats(),
            "attachment": self.attachment.stats(),
        }
