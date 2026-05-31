# pylint: disable=unused-import,abstract-method,unused-argument
##########################################################################################
# Imports
##########################################################################################
import json

from pathlib import Path
from markupsafe import Markup
from typing import Union, Optional, List, Tuple, Dict

import psynet.experiment
from psynet.timeline import (
    Timeline,
    CodeBlock,
    join,
    PageMaker,
)
from psynet.page import InfoPage
from psynet.modular_page import (
    ModularPage,
    PushButtonControl,
    Control,
    Prompt,
)
from psynet.utils import get_logger
from psynet.trial.create_and_rate import CreateAndRateTrialMakerMixin
from psynet.trial.imitation_chain import ImitationChainTrialMaker
from psynet.trial import ChainNode
from psynet.trial.create_and_rate import CreateAndRateNodeMixin
from psynet.trial.create_and_rate import (
    CreateTrialMixin,
    RateTrialMixin,
)
from psynet.trial.imitation_chain import ImitationChainTrial

from .game_parameters import (
    NUM_FORAGERS,
    OVERHEADS,
    POWER_ROLES,
    ASSETS_PATHS,
    MAX_NODES_PER_CHAIN,
    NUMBER_OF_TRIALS,
    RNG,
    WORLD_WIDTH,
    WORLD_HEIGHT,
    NUM_ROUNDS,
    COLLECTION_CHANCE,
    FUEL_PER_MOVE,
    FORAGER_INITIAL_ENDOWMENT,
    FORAGER_MAX_VISIBILITY_INVESTMENT,
)
from .custom_pages import FuelInvestmentPage
from .variable_handler import VariableHandler
from .helper_classes import World

logger = get_logger()
variable_handler = VariableHandler()

##########################################################################################
# Prompt
##########################################################################################
class CustomPrompt(Prompt):

    macro = "timeout"
    external_template = "custom-prompt-with-timer.html"

    def __init__(
        self,
        timeout:int,
        timeout_answer:str='No answer',
        text: Union[None, str, Markup] = None,
        text_align: str = "left",
        buttons: Optional[List] = None,
        loop: bool = False,
    ):
        super().__init__(
            text=text,
            text_align=text_align,
            buttons=buttons,
            loop=loop,
        )
        self.timeoutSeconds = 10
        self.timeoutAnswer = timeout_answer


##########################################################################################
# Control
##########################################################################################
class CustomControl(Control):

    macro = "locating_foragers"
    external_template = "position-foragers-control.html"

    def __init__(self):
        super().__init__()
        self.test = "This is a new test"


class ForagingControl(Control):
    macro = "foraging_area"
    external_template = "foraging-control.html"

    def __init__(
        self,
        position: Tuple[int, int],
        coins: List[Tuple[int, int]],
        max_gear: int,
        context:Dict[str, Path],
    ) -> None:
        super().__init__(
            # show_next_button=False
        )
        self.pos_x = position[0]
        self.pos_y = position[1]
        logger.info("Entering page for foraging...")
        # Create world from json
        logger.info("Attempting to generate world...")
        world = World.generate_from_coins(coins)
        # logger.info(f"Coins in world: {self.world.coin_positions()}")
        self.map = world.generate_terrain()
        logger.info(f"Generated!")
        self.forager_url = context["forager_url"]
        self.coin_collected_url = context["coin_collected_url"]
        self.map_url = world.map_path
        self.num_foragers = NUM_FORAGERS
        assert(1 <= max_gear <=3), f"Error: max_gear should be between 1 and 3, but got {max_gear}"
        assert(isinstance(max_gear, int)), f"Error: max_gear should be an integer, but got {type(max_gear)}"
        self.max_gear = max_gear - 1 # to convert to index
        self.collection_chances = [COLLECTION_CHANCE(gear) for gear in range(1, 4)]
        self.enabled = ['true' if i < max_gear else 'false' for i in range(3)]
        self.fuel_per_move = FUEL_PER_MOVE
        logger.info("Ready to start foraging...")

    def format_answer(self, raw_answer, **kwargs):
        try:
            # assert raw_answer is not None
            # assert isinstance(raw_answer, list)
            # return raw_answer
            logger.info(f"Coins foraged: {raw_answer}")
            return raw_answer
        except (ValueError, AssertionError):
            return f"INVALID_RESPONSE"

##########################################################################################
# Pages
##########################################################################################
class CustomPage(ModularPage):

    def __init__(
        self,
        label,
        time_estimate:int,
        timeout: int=10,
        timeout_answer: str='No answer',
    ) -> None:

        # Initialize the modular page
        super().__init__(
            label=label,
            prompt=CustomPrompt(
                timeout=timeout,
                timeout_answer=timeout_answer,
                text="Please drag the icon you prefer on the right rectangle:",
            ),
            # prompt="Please drag the icon you prefer on the right rectangle:",
            control=CustomControl(),
            time_estimate=time_estimate,
            save_answer=label,
        )

    def format_answer(self, raw_answer, **kwargs):
        logger.info(f"Page Raw answer: {raw_answer}")

        raw_positions = raw_answer['placements']
        positions = dict()
        for dict_position in raw_positions:
            placed = dict_position['placed']
            forager_id = dict_position['id'][-1]
            if placed:
                positions[forager_id] = (dict_position['x'], dict_position['y'])
            else:
                positions[forager_id] = (
                    RNG.integers(0, WORLD_WIDTH, 1),
                    RNG.integers(0, WORLD_HEIGHT, 1)
                )  # <= modify depending on expected performance

        logger.info(f"Positions: {positions}")
        return positions


##########################################################################################
# Node
##########################################################################################
class CustomNode(CreateAndRateNodeMixin, ChainNode):

    def create_definition_from_seed(self, seed, experiment, participant):
        return seed

##########################################################################################
# TrialMaker
##########################################################################################
class CreateAndRateTrialMaker(CreateAndRateTrialMakerMixin, ImitationChainTrialMaker):
    pass

##########################################################################################
# Coordinator Trial
##########################################################################################
class CoordinatorTrial(CreateTrialMixin, ImitationChainTrial):

    time_estimate = 320
    accumulate_answers = True

    def show_trial(self, experiment, participant):
        return join([
            #---------------------------------------
            # INSTRUCTIONS
            #---------------------------------------
            InfoPage(
                "This is the INSTRUCTIONS",
                time_estimate=self.time_estimate,
            ),
            #---------------------------------------
            # ROUNDS
            #---------------------------------------
            self.get_rounds(),
            #---------------------------------------
            # DEBRIEF
            #---------------------------------------
            ModularPage(
                label="locations",
                prompt="This is all folks!",
                control=PushButtonControl(
                    labels=["Next"],
                    choices=["[pos1, pos2]"]
                ),
                time_estimate=self.time_estimate,
            )
        ])

    def get_rounds(self):
        # ---------------------------------------
        # LIST OF ROUNDS
        # ---------------------------------------
        list_of_lists = [
            # ---------------------------------------
            # SINGLE ROUND
            # ---------------------------------------
            [
                CustomPage(
                    label=f"positions-{i}",
                    time_estimate=20,
                ),
                CodeBlock(
                    lambda participant: logger.info(f"Answer accumulators: {participant.answer_accumulators}"),
                ),
                InfoPage(
                    f"{self.get_value_from_last_answer()}",
                    time_estimate=5
                ),
            ]
            for i in range(NUM_ROUNDS)
        ]
        list_of_lists = [page for list_ in list_of_lists for page in list_]
        return join(list_of_lists)

    def get_value_from_last_answer(self):
        logger.info(f"Answer accumulators: {self.participant.answer_accumulators}")
        if len(self.participant.answer_accumulators) > 0:
            last_answer = self.participant.answer_accumulators[-1]
            logger.info(f"Last answer: {last_answer}")
            answers = []
            for key, value in last_answer.items():
                answers.append(value)
            if len(answers) > 0:
                return answers[-1]
        return "Hang tight!"

##########################################################################################
# Forager Trial
##########################################################################################
class ForagerTrial(RateTrialMixin, ImitationChainTrial):
    time_estimate = 320
    accumulate_answers = True
    fuel_investment_label = "fuel-investment"
    max_visible_area = 81

    with open("./static/map0.json") as f:
        coins = json.load(f)

    def show_trial(self, experiment, participant):
        current_fuel = self.initialize_fuel(participant)
        return join([
            FuelInvestmentPage(
                label=self.fuel_investment_label,
                current_fuel=current_fuel,
                max_investment=FORAGER_MAX_VISIBILITY_INVESTMENT,
                time_estimate=10,
            ),
            CodeBlock(
                lambda participant: self.save_visibility_investment(participant),
            ),
            ModularPage(
                label="locations",
                prompt="This harvests the coins",
                control=PushButtonControl(
                    labels=["Next"],
                    choices=[0]
                ),
                time_estimate=self.time_estimate,
            ),
            ModularPage(
                label="foraging",
                prompt="Go forage!",
                control=ForagingControl(
                    position=(20, 20),
                    coins=self.coins,
                    max_gear=3,
                    context=self.context,
                ),
                time_estimate=self.time_estimate,
            ),
            PageMaker(
                lambda participant: self.make_visibility_verification_page(participant),
                time_estimate=10,
            ),
            PageMaker(
                lambda participant: self.make_visibility_map_preview_page(participant),
                time_estimate=10,
            ),
        ])

    def initialize_fuel(self, participant):
        if not participant.var.has("forager_fuel"):
            participant.var.set("forager_fuel", FORAGER_INITIAL_ENDOWMENT)

        trial_vars = participant.current_trial.vars

        if "starting_fuel" not in trial_vars:
            current_fuel = int(participant.var.forager_fuel)
            trial_vars["starting_fuel"] = current_fuel
            trial_vars["current_fuel"] = current_fuel
            trial_vars["visibility_investment"] = 0

        return int(trial_vars["starting_fuel"])

    def save_visibility_investment(self, participant):
        investment = None

        for answers in reversed(participant.answer_accumulators):
            if self.fuel_investment_label in answers:
                investment = answers[self.fuel_investment_label]
                break

        if investment is None:
            raise ValueError(
                f"Could not find '{self.fuel_investment_label}' in participant.answer_accumulators. "
                f"Current answer_accumulators: {participant.answer_accumulators}"
            )

        investment = int(investment)

        current_fuel = int(participant.current_trial.vars["current_fuel"])
        max_allowed = min(current_fuel, FORAGER_MAX_VISIBILITY_INVESTMENT)

        if investment < 0 or investment > max_allowed:
            raise ValueError(
                f"Invalid visibility investment {investment}; expected 0-{max_allowed}."
            )

        remaining_fuel = current_fuel - investment

        participant.current_trial.vars["visibility_investment"] = investment
        participant.current_trial.vars["current_fuel"] = remaining_fuel
        participant.var.set("forager_fuel", remaining_fuel)

        logger.info(
            f"Saved visibility investment: investment={investment}, "
            f"starting_fuel={current_fuel}, remaining_fuel={remaining_fuel}"
        )

    def get_visibility_stats(self, participant):
        trial_vars = participant.current_trial.vars

        invested_fuel = int(trial_vars.get("visibility_investment", 0))
        max_investment_fuel = int(FORAGER_MAX_VISIBILITY_INVESTMENT)

        investment_percentage = invested_fuel / max_investment_fuel
        computed_visible_area = self.max_visible_area * investment_percentage

        return {
            "invested_fuel": invested_fuel,
            "max_investment_fuel": max_investment_fuel,
            "investment_percentage": investment_percentage,
            "computed_visible_area": computed_visible_area,
        }

    def make_visibility_verification_page(self, participant):
        stats = self.get_visibility_stats(participant)

        invested_fuel = stats["invested_fuel"]
        max_investment_fuel = stats["max_investment_fuel"]
        investment_percentage = stats["investment_percentage"]
        computed_visible_area = stats["computed_visible_area"]

        html = f"""
        <h3>Visibility Investment Check</h3>

        <p>This page is only for testing whether the fuel investment value was passed correctly.</p>

        <hr>

        <p><strong>Invested fuel received from previous page:</strong> {invested_fuel}</p>
        <p><strong>Maximum investment fuel:</strong> {max_investment_fuel}</p>
        <p><strong>Investment percentage:</strong> {investment_percentage:.0%}</p>

        <hr>

        <p><strong>Maximum visible area:</strong> {self.max_visible_area}</p>
        <p><strong>Computed visible area:</strong> {computed_visible_area:.1f}</p>

        <hr>

        <p>
            Formula used:
            <code>computed_visible_area = max_visible_area * invested_fuel / max_investment_fuel</code>
        </p>
        """

        return InfoPage(
            Markup(html),
            time_estimate=10,
        )

    def make_visibility_map_preview_page(self, participant):
        stats = self.get_visibility_stats(participant)

        invested_fuel = stats["invested_fuel"]
        investment_percentage = stats["investment_percentage"]
        computed_visible_area = stats["computed_visible_area"]

        map_width = 11
        map_height = 11
        total_area = map_width * map_height

        center_x = map_width // 2
        center_y = map_height // 2

        # Convert visible area into an approximate square radius.
        # For now we use square visibility because it is easier to debug on a grid.
        visible_tiles = int(round(computed_visible_area))
        visible_tiles = max(0, min(visible_tiles, total_area))

        visible_side_length = int(round(visible_tiles ** 0.5))
        visible_side_length = max(1, min(visible_side_length, min(map_width, map_height)))

        visible_radius = visible_side_length // 2

        cells = []
        actual_visible_tiles = 0

        for y in range(map_height):
            for x in range(map_width):
                is_forager = x == center_x and y == center_y

                is_visible = (
                        abs(x - center_x) <= visible_radius
                        and abs(y - center_y) <= visible_radius
                )

                if is_visible:
                    actual_visible_tiles += 1

                if is_forager:
                    cell_html = """
                    <div class="map-cell visible-cell forager-cell">
                        <img src="/static/forager.png" class="forager-icon">
                    </div>
                    """
                elif is_visible:
                    cell_html = '<div class="map-cell visible-cell"></div>'
                else:
                    cell_html = '<div class="map-cell hidden-cell"></div>'

                cells.append(cell_html)

        grid_html = "".join(cells)

        html = f"""
        <h3>Visibility Map Preview</h3>

        <p>This is a temporary preview of the forager's visible area.</p>

        <hr>

        <p><strong>Invested fuel:</strong> {invested_fuel}</p>
        <p><strong>Investment percentage:</strong> {investment_percentage:.0%}</p>
        <p><strong>Target visible area:</strong> {computed_visible_area:.1f} / {self.max_visible_area}</p>
        <p><strong>Approximate visible side length:</strong> {visible_side_length}</p>
        <p><strong>Actual visible tiles shown:</strong> {actual_visible_tiles} / {total_area}</p>

        <div style="
            display: grid;
            grid-template-columns: repeat({map_width}, 36px);
            grid-template-rows: repeat({map_height}, 36px);
            gap: 3px;
            margin-top: 20px;
            margin-bottom: 20px;
        ">
            {grid_html}
        </div>

        <style>
            .map-cell {{
                width: 36px;
                height: 36px;
                border: 1px solid #999;
                box-sizing: border-box;
                display: flex;
                align-items: center;
                justify-content: center;
            }}

            .visible-cell {{
                background-color: #ffd966;
            }}

            .hidden-cell {{
                background-color: #444;
            }}

            .forager-cell {{
                background-color: #f6b26b;
                border: 2px solid #cc0000;
            }}

            .forager-icon {{
                width: 28px;
                height: 28px;
                object-fit: contain;
            }}
        </style>

        <p>
            Yellow tiles = visible area<br>
            Dark tiles = hidden area<br>
            Forager icon = current forager position
        </p>
        """

        return InfoPage(
            Markup(html),
            time_estimate=10,
        )

    def format_answer(self, raw_answer, **kwargs):
        return {}
    # def format_answer(self, raw_answer, **kwargs):
    #     answer = raw_answer['locations']
    #     return answer


##########################################################################################
# Experiment
##########################################################################################

START_NODES = [
    CustomNode(
        context=ASSETS_PATHS,
        seed={
            "commission": 0.5,
        },
        participant_group="forager"
    )
]


def get_trial_maker():

    return CreateAndRateTrialMaker(
        n_creators=1,
        n_raters=NUM_FORAGERS,
        node_class=CustomNode,
        creator_class=CoordinatorTrial,
        rater_class=ForagerTrial,
        # mixin params
        include_previous_iteration=True,
        rate_mode="rate",
        target_selection_method="one",
        verbose=True,  # for the demo
        # trial_maker params
        id_="coordinator_and_foragers_trial_maker",
        chain_type="across",
        expected_trials_per_participant=NUMBER_OF_TRIALS,
        max_trials_per_participant=NUMBER_OF_TRIALS,
        start_nodes=START_NODES,
        chains_per_experiment=len(START_NODES),
        balance_across_chains=False,
        check_performance_at_end=True,
        check_performance_every_trial=False,
        propagate_failure=False,
        recruit_mode="n_trials",
        target_n_participants=None,
        wait_for_networks=False,
        max_nodes_per_chain=MAX_NODES_PER_CHAIN,
        choose_participant_group=lambda participant: participant.var.participant_group,
    )

class Exp(psynet.experiment.Experiment):
    label = "Coordinators and Foragers Experiment"
    initial_recruitment_size = 1

    timeline = Timeline(
        ############################################
        # Experiment starts here
        ############################################
        CodeBlock(
            lambda participant: participant.var.set(
                "participant_group",
                # RNG.choice(POWER_ROLES),
                "forager",
            )
        ),
        # Start the game with trial maker
        get_trial_maker()
    )


