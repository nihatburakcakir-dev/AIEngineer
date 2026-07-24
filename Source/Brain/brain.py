from Source.Knowledge.retriever import Retriever
from Source.Knowledge.Reflection.reflection_retriever import ReflectionEngine
from Source.Knowledge.document_knowledge import DocumentKnowledge
from Source.Knowledge.unity_expertise import UnityExpertise
from Source.Core.Config.config_manager import ConfigManager
from Source.Brain.prompt_builder import PromptBuilder
from Source.LLM.client import LLMClient
from Source.LLM.prompt import SYSTEM_PROMPT
from Source.LLM.workflow_parser import WorkflowParser
from Source.Planner.planner import Planner
from Source.Core.Pipeline.command_pipeline import CommandPipeline
from Source.Core.Fusion.visual_fusion import VisualFusionEngine
from Source.Core.Planner.action_planner import ActionPlanner
from Source.Core.Character.character_pipeline import CharacterGenerationPipeline

import traceback
import logging

logger = logging.getLogger(__name__)

def _dbg(*args, **kwargs):
    """Debug output helper: log to logger.info if available, and keep printing to stdout to preserve behavior."""
    try:
        # join args into a single message for logger
        logger.info(" ".join(str(a) for a in args))
    except Exception:
        # logging may not be configured; ignore
        pass
    # Preserve existing behavior for callers that rely on stdout prints
    print(*args, **kwargs)


class Brain:

    def __init__(self):

        self.retriever = Retriever()

        self.reflection = ReflectionEngine()
        self.command_pipeline = CommandPipeline()
        self.visual_fusion = VisualFusionEngine()
        self.visual_planner = ActionPlanner()
        self.character_pipeline = CharacterGenerationPipeline()
        self.documents = DocumentKnowledge()
        self.unity_expertise = UnityExpertise(ConfigManager().project_root)

        self.builder = PromptBuilder()

        self.client = LLMClient()

        self.parser = WorkflowParser()

        self.planner = Planner()


    def think(self, request):

        try:

            _dbg("=" * 60)
            _dbg("BRAIN")
            _dbg("=" * 60)

            context = {

                                "scene":
                    self.retriever.scene_objects(),

                "reflection": {

                    "classes":
                        self.reflection.count(),

                    "assemblies":
                        self.reflection.assemblies()

                },

                "project":{

                    "prefabs":[
                        x["name"]
                        for x in self.retriever.project_assets_by_type(
                            "Prefab"
                        )
                    ],

                    "materials":[
                        x["name"]
                        for x in self.retriever.project_assets_by_type(
                            "Material"
                        )
                    ],

                    "textures":[
                        x["name"]
                        for x in self.retriever.project_assets_by_type(
                            "Texture"
                        )
                    ],

                    "audio":[
                        x["name"]
                        for x in self.retriever.project_assets_by_type(
                            "Audio"
                        )
                    ],

                    "scripts":[
                        x["name"]
                        for x in self.retriever.project_assets_by_type(
                            "Script"
                        )
                    ],

                    "animations":[
                        x["name"]
                        for x in self.retriever.project_assets_by_type(
                            "Animation"
                        )
                    ]

                }

            }

            _dbg("Scene Objects :", len(context["scene"]))
            _dbg("Prefabs      :", len(context["project"]["prefabs"]))
            _dbg("Materials    :", len(context["project"]["materials"]))
            _dbg("Textures     :", len(context["project"]["textures"]))
            _dbg("Reflection   :", context["reflection"]["classes"])

            command = self.command_pipeline.process(request)

            context["command"] = command.to_dict()

            context["documents"] = self.documents.get_document(request)
            context["unity_expertise"] = self.unity_expertise.context_for(
                request,
                context["documents"],
            )

            _dbg("Intent       :", command.intent)
            _dbg("Target       :", command.target)
            _dbg("Docs found   :", len(context["documents"]))
            prompt = (

                SYSTEM_PROMPT

                + "\n\n"

                + self.builder.build(

                    request,

                    context

                )

            )

            prompt = prompt.replace(
                "\ufeff",
                ""
            )

            _dbg("Prompt Ready")

            _dbg(">>> BEFORE LLM")

            response = self.client.generate(
                prompt
            )

            _dbg(">>> AFTER LLM")

            _dbg("=" * 60)
            _dbg("LLM RESPONSE")
            _dbg("=" * 60)
            _dbg(response)
            _dbg("=" * 60)

            _dbg("LLM Finished")

            _dbg(">>> BEFORE PARSER")

            tasks = self.parser.parse(
                response
            )

            _dbg(">>> AFTER PARSER")

            _dbg("Parser Finished")

            _dbg(">>> BEFORE PLANNER")

            tasks = self.planner.plan(
                tasks
            )

            _dbg(">>> AFTER PLANNER")

            _dbg("Planner Finished")

            return tasks

        except Exception:

            _dbg()

            _dbg("=" * 60)
            _dbg("BRAIN ERROR")
            _dbg("=" * 60)

            traceback.print_exc()

            raise

    def analyze_image(self, image_path, request="Bu referans görseldeki Unity ekranını kur"):
        """Return a reviewable Unity action plan sourced from an image reference."""
        command = self.command_pipeline.process_image(request, image_path, self.visual_fusion.vision_client)
        return self.visual_planner.build(command)

    def generate_character_from_image(self, image_path, request="Bu karakter görselinden prefab oluştur", name=None):
        command = self.command_pipeline.process_character_image(request, image_path, self.character_pipeline.vision_client, name)
        return self.visual_planner.build(command)




