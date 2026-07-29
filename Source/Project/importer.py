from Source.Knowledge.database import Database
import os
import logging

logger = logging.getLogger(__name__)

def _dbg(*args, **kwargs):
    try:
        logger.info(" ".join(str(a) for a in args))
    except Exception:
        pass
    print(*args, **kwargs)

class ProjectImporter:

    def __init__(self):

        self.db=Database()

    def import_project(
        self,
        project
    ):

        self.db.clear_project()

        mapping={

            "prefabs":"Prefab",

            "materials":"Material",

            "textures":"Texture",

            "audio":"Audio",

            "scripts":"Script",

            "animations":"Animation"

        }

        for key,assetType in mapping.items():

            for path in project.get(key,[]):

                self.db.insert_project_asset(

                    os.path.splitext(

                        os.path.basename(path)

                    )[0],

                    assetType,

                    path

                )

        self.db.commit()

        _dbg()

        _dbg("="*60)

        _dbg("PROJECT IMPORT")

        _dbg("="*60)

        _dbg(

            "Asset Count :",

            self.db.project_count()

        )
