import shutil
import time
import zipfile
from datetime import datetime
from pathlib import Path
from sys import platform

from invoke.tasks import task
from tqdm import tqdm
import polars as pl

# Publish task constants
PUBLISH_3D = "3d"
PUBLISH_DOC = "doc"
PUBLISH_DXF = "dxf"
PUBLISH_PCB = "pcb"
PUBLISH_PRODUCTION = "prod"
PUBLISH_SCH = "sch"
PUBLISH_BOM = "bom"

OUTPUT_DIR_NAME = PUBLISH_PRODUCTION
OUTPUT_BACKUP_DIR_NAME = ".backup"

if platform.startswith("win"):
    KICAD_BIN_PATH = "C:\\Program Files\\KiCad\\9.0\\bin\\"
    # KICAD_CLI_TOOL = f"{KICAD_BIN_PATH}kicad-cli"
    KICAD_CLI_TOOL = "kicad-cli"
    OUTPUT_PATH_FAB = f".\\output\\{OUTPUT_DIR_NAME}\\"
    OUTPUT_PATH_STEP = ".\\output\\3d\\"
    OUTPUT_PATH = ".\\output\\"
    BACKUP_PATH = f".\\output\\{OUTPUT_BACKUP_DIR_NAME}\\"
elif platform.startswith("darwin"):
    KICAD_CLI_TOOL = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
    OUTPUT_PATH_FAB = f"./output/{OUTPUT_DIR_NAME}/"
    OUTPUT_PATH_STEP = "./output/3d/"
    OUTPUT_PATH = "./output/"
    BACKUP_PATH = f"./output/{OUTPUT_BACKUP_DIR_NAME}/"
else:
    KICAD_CLI_TOOL = "kicad-cli"
    OUTPUT_PATH_FAB = f"./output/{OUTPUT_DIR_NAME}/"
    OUTPUT_PATH_STEP = "./output/3d/"
    OUTPUT_PATH = "./output/"
    BACKUP_PATH = f"./output/{OUTPUT_BACKUP_DIR_NAME}/"

# print(platform)
# print(KICAD_CLI_TOOL)

TDT = datetime.today()
TDT_STRING = f"{TDT.day:02}-{TDT.month:02}-{TDT.year:04}-{TDT.hour:02}-{TDT.minute:02}-{TDT.second:02}"

CWD = Path.cwd()

# checking if target directory exists
if Path(OUTPUT_PATH_FAB).exists():
    # checking if target directory is not empty
    if any(Path(OUTPUT_PATH_FAB).iterdir()):  # return False if iter is Empty
        # print(f"Creating backup for {OUTPUT_PATH_FAB}...")
        # checking if backup folder exists
        if not Path(BACKUP_PATH).exists():
            Path(BACKUP_PATH).mkdir()
        # creating backup archive of current target folder
        with zipfile.ZipFile(
            Path(f"{BACKUP_PATH}{TDT_STRING}.zip"), mode="w"
        ) as archive:
            for file in tqdm(
                Path(OUTPUT_PATH_FAB).iterdir(),
                desc="Creating backup...",
                ncols=100,
                total=len(list(Path(OUTPUT_PATH_FAB).glob("*"))),
            ):
                archive.write(file, arcname=file.name)
                time.sleep(0.01)
    shutil.rmtree(Path(OUTPUT_PATH_FAB))
else:
    if Path(OUTPUT_PATH).exists():
        Path(OUTPUT_PATH_FAB).mkdir()
    else:
        Path(OUTPUT_PATH).mkdir()
        Path(OUTPUT_PATH_FAB).mkdir()

# creating target directory
# Path(OUTPUT_PATH_FAB).mkdir()

BOM_FIELDS = (
    "Reference,Part number,Value,Footprint,${QUANTITY},${DNP},Link,Variant,LCSC Part #"
)
BOM_FIELDS_NAME = (
    "Designator,Part number,Value,Footprint,Quantity,DNP,Link,Variant,LCSC Part #"
)
BOM_GROUP_BY = "Part number,Value,Variant,${DNP}"

GERBERS_LAYERS = (
    "F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts,User.Drawings"
)
GERBERS_OPTIONS = "--ev --subtract-soldermask --no-protel-ext"

PNP_OPTIONS = (
    '--side "both" --format "csv" --use-drill-file-origin --units "mm" --exclude-dnp'
)

ASSEMBLY_LAYERS = "F.Fab,F.Courtyard,Edge.Cuts,User.Drawings"
ASSEMBLY_LAYERS_BOT = "B.Fab,B.Courtyard,Edge.Cuts"
ASSEMBLY_OPTIONS = "--ev --ibt --black-and-white"
ASSEMBLY_OPTIONS_BOT = "-m --ev --ibt --black-and-white"

# File extension constants
PROJECT_EXTENSION = ".kicad_pro"
SCHEMA_EXTENSION = ".kicad_sch"
PCB_EXTENSION = ".kicad_pcb"
PROJECT_NAME = ""

for file in CWD.iterdir():
    if file.suffix == PROJECT_EXTENSION:
        PROJECT_NAME_LIST = file.name.split(".")[:-1]
        if len(PROJECT_NAME_LIST) > 1:
            for part in PROJECT_NAME_LIST:
                PROJECT_NAME = f"{PROJECT_NAME}{part}."
            PROJECT_NAME = PROJECT_NAME[:-1]
        else:
            PROJECT_NAME = PROJECT_NAME_LIST[0]
        # print(PROJECT_NAME)
        # print(PROJECT_NAME_LIST)
    if file.suffix == PCB_EXTENSION:
        with file.open() as f:
            for line in f:
                if '(rev "' in line:
                    revision_letter = (
                        line.strip("\t\n\r()").replace('"', "").split(" ")[1]
                    )
                if "signal)" in line or "power)" in line:
                    layer_name = line.split(" ")[1].strip('"')
                    GERBERS_LAYERS = f"{layer_name},{GERBERS_LAYERS}"


@task
def scheme(ctx):
    # print(f"Trying to plot schematic for {PROJECT_NAME} Rev. {revision_letter}") TODO: remake to log
    pdf_sch_file = Path(
        f"{OUTPUT_PATH}{PROJECT_NAME}-rev-{revision_letter.lower()}-sch.pdf"
    )
    if pdf_sch_file.exists():
        pdf_sch_file.unlink()
    result = ctx.run(
        f'"{KICAD_CLI_TOOL}" sch export pdf -o {OUTPUT_PATH}{PROJECT_NAME}-rev-{revision_letter.lower()}-sch.pdf -t "Nord" {PROJECT_NAME}{SCHEMA_EXTENSION}',
        hide=True,
        warn=True,
    )
    if not result.ok:
        print(result.stdout.splitlines())


@task
def bom(ctx):
    # print(f"Trying to export BOM for {PROJECT_NAME} Rev. {revision_letter}") TODO: remake to log
    result = ctx.run(
        f'"{KICAD_CLI_TOOL}" sch export bom --exclude-dnp --ref-range-delimiter "" -o {OUTPUT_PATH_FAB}{PROJECT_NAME}-rev-{revision_letter.lower()}-bom.csv --fields "{BOM_FIELDS}" --labels "{BOM_FIELDS_NAME}" --group-by "{BOM_GROUP_BY}" {PROJECT_NAME}{SCHEMA_EXTENSION}',
        hide=True,
        warn=True,
    )
    if not result.ok:
        print(result.stdout.splitlines())


@task
def step(ctx):
    result = ctx.run(
        f'"{KICAD_CLI_TOOL}" pcb export step -o {OUTPUT_PATH_STEP}{PROJECT_NAME}.step -f --grid-origin --no-dnp --subst-models --include-tracks --include-zones {PROJECT_NAME}{PCB_EXTENSION}',
        hide=True,
        warn=True,
    )
    if not result.ok:
        print(result.stdout.splitlines())


@task
def gerber(ctx):
    # print(f"Trying to export Gerber files for {PROJECT_NAME} Rev. {revision_letter}") TODO: remake to log
    result = ctx.run(
        f'"{KICAD_CLI_TOOL}" pcb export gerbers -o {OUTPUT_PATH_FAB} -l "{GERBERS_LAYERS}" {GERBERS_OPTIONS} {PROJECT_NAME}{PCB_EXTENSION}',
        hide=True,
        warn=True,
    )
    if not result.ok:
        print(result.stdout.splitlines())

    print("Renaming Gerbers...")
    for file in list(Path(OUTPUT_PATH_FAB).glob("*")):
        if file.suffix == ".gbr" or file.suffix == ".gbrjob":
            old_file_name = file.name.split("-")
            file.rename(
                Path(
                    f"{OUTPUT_PATH_FAB}{PROJECT_NAME}-rev-{revision_letter.lower()}-{old_file_name[-1:][0]}"
                )
            )
        if file.suffix == ".drl":
            old_file_name = file.name.split("-")
            file.rename(
                Path(
                    f"{OUTPUT_PATH_FAB}{PROJECT_NAME}-rev-{revision_letter.lower()}-{old_file_name[-1:][0]}"
                )
            )
        time.sleep(0.01)


@task
def pnp(ctx):
    # print(f"Trying to export PnP files for {PROJECT_NAME} Rev. {revision_letter}") TODO: remake to log
    result = ctx.run(
        f'"{KICAD_CLI_TOOL}" pcb export pos -o {OUTPUT_PATH_FAB}{PROJECT_NAME}-rev-{revision_letter.lower()}-pnp.csv {PNP_OPTIONS} {PROJECT_NAME}{PCB_EXTENSION}',
        hide=True,
        warn=True,
    )
    if not result.ok:
        print(result.stdout.splitlines())

    df = pl.read_csv(
        f"{OUTPUT_PATH_FAB}{PROJECT_NAME}-rev-{revision_letter.lower()}-pnp.csv"
    )
    df = df.select(
        [
            pl.col("Ref").alias("Designator"),
            pl.col("PosX").alias("MidX"),
            pl.col("PosY").alias("MidY"),
            pl.col("Rot").alias("Rotation"),
            pl.col("Side").alias("Layer"),
        ]
    )
    df.write_csv(
        f"{OUTPUT_PATH_FAB}{PROJECT_NAME}-rev-{revision_letter.lower()}-pnp-jlc.csv"
    )


@task
def drill(ctx):
    result = ctx.run(
        f'"{KICAD_CLI_TOOL}" pcb export drill --excellon-separate-th -o {OUTPUT_PATH_FAB} {PROJECT_NAME}{PCB_EXTENSION}',
        hide=True,
        warn=True,
    )
    if not result.ok:
        print(result.stdout.splitlines()[-1])
    print("Renaming NC Drills...")
    for file in list(Path(OUTPUT_PATH_FAB).glob("*")):
        if file.suffix == ".drl":
            old_file_name = file.name.split("-")
            file.rename(
                Path(
                    f"{OUTPUT_PATH_FAB}{PROJECT_NAME}-rev-{revision_letter.lower()}-{old_file_name[-1:][0]}"
                )
            )
        time.sleep(0.01)


@task
def assembly(ctx):
    # print(f"Trying to plot assembly file for {PROJECT_NAME} Rev. {revision_letter}") TODO: remake to log
    result = ctx.run(
        f'"{KICAD_CLI_TOOL}" pcb export pdf -o {OUTPUT_PATH_FAB}{PROJECT_NAME}-rev-{revision_letter.lower()}-assembly-top.pdf -l "{ASSEMBLY_LAYERS}" {ASSEMBLY_OPTIONS} {PROJECT_NAME}{PCB_EXTENSION}',
        hide=True,
        warn=True,
    )
    if not result.ok:
        print(result.stdout.splitlines())

    result = ctx.run(
        f'"{KICAD_CLI_TOOL}" pcb export pdf -o {OUTPUT_PATH_FAB}{PROJECT_NAME}-rev-{revision_letter.lower()}-assembly-bottom.pdf -l "{ASSEMBLY_LAYERS_BOT}" {ASSEMBLY_OPTIONS_BOT} {PROJECT_NAME}{PCB_EXTENSION}',
        hide=True,
        warn=True,
    )
    if not result.ok:
        print(result.stdout.splitlines())


@task(gerber, drill, pnp, bom, assembly)
def archive(ctx):
    with zipfile.ZipFile(
        Path(
            f"{OUTPUT_PATH}{PROJECT_NAME}-rev-{revision_letter.lower()}-{TDT_STRING}.zip"
        ),
        mode="w",
    ) as archive:
        for file in tqdm(
            Path(OUTPUT_PATH_FAB).iterdir(),
            desc="Creating archive...",
            ncols=100,
            total=len(list(Path(OUTPUT_PATH_FAB).glob("*"))),
        ):
            archive.write(file, arcname=file.name)
            time.sleep(0.01)


@task(scheme, gerber, drill, pnp, bom, assembly, step)
def publish(ctx, publish_root):
    OUTPUT_PATH_PUBLISH = f"{publish_root}/rev {revision_letter.lower()}"
    OUTPUT_PATH_PUBLISH_BACKUP = f"{publish_root}/.backup/"
    if Path(OUTPUT_PATH_PUBLISH).exists():
        # checking if target directory is not empty
        if any(Path(OUTPUT_PATH_PUBLISH).iterdir()):  # return False if iter is Empty
            # print(f"Creating backup for {OUTPUT_PATH_FAB}...")
            # checking if backup folder exists
            if not Path(OUTPUT_PATH_PUBLISH_BACKUP).exists():
                Path(OUTPUT_PATH_PUBLISH_BACKUP).mkdir()
            # creating backup archive of current target folder
            shutil.make_archive(
                str(
                    Path(
                        f"{OUTPUT_PATH_PUBLISH_BACKUP}rev-{revision_letter.lower()}-{TDT_STRING}.zip"
                    )
                ),
                "zip",
                Path(OUTPUT_PATH_PUBLISH),
            )
            shutil.rmtree(Path(OUTPUT_PATH_PUBLISH))

    Path(f"{publish_root}/rev {revision_letter.lower()}").mkdir()
    Path(f"{publish_root}/rev {revision_letter.lower()}/{PUBLISH_3D}").mkdir()
    for file in tqdm(
        Path(f"{OUTPUT_PATH}/{PUBLISH_3D}").iterdir(),
        desc="Publishing 3d models...",
        ncols=100,
        total=len(list(Path(f"{OUTPUT_PATH}/{PUBLISH_3D}").glob("*"))),
    ):
        if file.is_file():
            shutil.copy2(
                file,
                Path(f"{publish_root}/rev {revision_letter.lower()}/{PUBLISH_3D}"),
            )
    Path(f"{publish_root}/rev {revision_letter.lower()}/{PUBLISH_DOC}").mkdir()
    for file in tqdm(
        Path("./docs").iterdir(),
        desc="Publishing docs...",
        ncols=100,
        total=len(list(Path("./docs").glob("*"))),
    ):
        if file.is_file():
            shutil.copy2(
                file,
                Path(f"{publish_root}/rev {revision_letter.lower()}/{PUBLISH_DOC}"),
            )

    Path(f"{publish_root}/rev {revision_letter.lower()}/{PUBLISH_PCB}").mkdir()
    for file in tqdm(
        Path(".").iterdir(),
        desc="Publishing pcb project...",
        ncols=100,
        total=len(list(Path(".").glob("*"))),
    ):
        if file.is_file():
            if (
                file.name == "sym-lib-table"
                or file.name == "fp-lib-table"
                or file.suffix.startswith(".kicad_")
            ):
                shutil.copy2(
                    file,
                    Path(f"{publish_root}/rev {revision_letter.lower()}/{PUBLISH_PCB}"),
                )

    Path(f"{publish_root}/rev {revision_letter.lower()}/{PUBLISH_PRODUCTION}").mkdir()

    for file in tqdm(
        Path(OUTPUT_PATH_FAB).iterdir(),
        desc="Publishing prod files...",
        ncols=100,
        total=len(list(Path(OUTPUT_PATH_FAB).glob("*"))),
    ):
        # print(file)
        shutil.copy2(
            file,
            Path(f"{publish_root}/rev {revision_letter.lower()}/{PUBLISH_PRODUCTION}"),
        )

    Path(f"{publish_root}/rev {revision_letter.lower()}/{PUBLISH_BOM}").mkdir()
    for file in tqdm(
        Path(f"{OUTPUT_PATH}/{PUBLISH_BOM}").iterdir(),
        desc="Publishing bill of materials...",
        ncols=100,
        total=len(list(Path(f"{OUTPUT_PATH}/{PUBLISH_BOM}").glob("*"))),
    ):
        if file.is_file():
            shutil.copy2(
                file,
                Path(f"{publish_root}/rev {revision_letter.lower()}/{PUBLISH_BOM}"),
            )

    Path(f"{publish_root}/rev {revision_letter.lower()}/{PUBLISH_SCH}").mkdir()

    shutil.copy2(
        f"{OUTPUT_PATH}{PROJECT_NAME}-rev-{revision_letter.lower()}-sch.pdf",
        f"{publish_root}/rev {revision_letter.lower()}/{PUBLISH_SCH}",
    )
