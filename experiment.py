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
from psynet.page import InfoPage, UnityPage
from psynet.modular_page import (
    ModularPage,
    PushButtonControl,
    Control,
    Prompt, NullControl,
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
    FORAGER_INITIAL_COINS,
    FORAGER_MAX_VISIBILITY_INVESTMENT,
)
from .custom_pages import CoinInvestmentPage
from .variable_handler import VariableHandler
from .helper_classes import World
from .linearQ import TilesQ

logger = get_logger()
variable_handler = VariableHandler()

max_distance = ((WORLD_WIDTH**2 + WORLD_HEIGHT**2)**0.5)
num_actions = 1 # dummy action
state_scales = [
    {'min':0.0, 'max':1.0}, # commission rate
    {'min':0.0, 'max':10.0}, # investment amount
    {'min':0.0, 'max':max_distance}, # min_distance_forage1
    {'min':0.0, 'max':max_distance}, # min_distance_forage2
]
tiles_parameters = {
    'numDims': 4,
    'numTilings': 6,
    'numTiles': [8, 8, 8, 8],
    'scaleFactors':state_scales,
    'maxSize':4096,
    'alpha':0.1,
    'num_actions': num_actions
}
reward_approximator_path = './reward_approximator.pkl' # HOW TO DEPLOY THIS IN REAL TIME FOR ALL PARTICIPANTS?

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

class RoundSummaryPrompt(Prompt):

    macro = "round_summary"
    external_template = "foraging-round-summary-prompt.html"

    def __init__(
        self,
        assigned_position,
        visible_side_length: int,
        visibility_cost_percent: int,
        invested_coin_units: int,
        starting_coin_units: int,
        coins_after_investment: int,
        commission_rate: float,
        tax_paid: int,
        net_collected: int,
        ending_coin_units: int,
        initial_movement_fuel_percent: float,
        movement_fuel_spent_percent: float,
        final_fuel_percent: float,
        steps_taken: int,
        coins_collected: int,
        final_position,
    ):
        super().__init__()

        self.assigned_position = assigned_position
        self.visible_side_length = visible_side_length

        self.visibility_cost_percent = visibility_cost_percent
        self.invested_coin_units = invested_coin_units
        self.starting_coin_units = starting_coin_units
        self.coins_after_investment = coins_after_investment
        self.commission_rate = commission_rate
        self.tax_paid = tax_paid
        self.net_collected = net_collected
        self.ending_coin_units = ending_coin_units

        self.initial_movement_fuel_percent = initial_movement_fuel_percent
        self.movement_fuel_spent_percent = movement_fuel_spent_percent
        self.final_fuel_percent = final_fuel_percent

        self.steps_taken = steps_taken
        self.coins_collected = coins_collected
        self.final_position = final_position

##########################################################################################
# Control
##########################################################################################
class CustomControl(Control):

    macro = "locating_foragers"
    external_template = "position-foragers-control.html"

    def __init__(self):
        super().__init__()
        self.test = "This is a new test"
        self.world_width = WORLD_WIDTH
        self.world_height = WORLD_HEIGHT


class ForagingControl(Control):
    macro = "foraging_area"
    external_template = "foraging-control.html"

    VIEW_SIZE = 11
    MAX_VISIBLE_RADIUS = VIEW_SIZE // 2

    def __init__(
        self,
        position: Tuple[int, int],
        visible_radius: int,
        initial_fuel_percent: int,
        coins: List[Tuple[int, int]],
        max_gear: int,
        context:Dict[str, Path],
    ) -> None:
        super().__init__(
            # show_next_button=False
        )
        self.pos_x = position[0]
        self.pos_y = position[1]

        self.view_size = self.VIEW_SIZE
        self.visible_radius = int(visible_radius)
        assert 0 <= self.visible_radius <= self.MAX_VISIBLE_RADIUS, (
            f"visible_radius must be between 0 and {self.MAX_VISIBLE_RADIUS}, "
            f"but got {self.visible_radius}"
        )
        logger.info(
            f"Entering page for foraging at position={position}, "
            f"visible_radius={self.visible_radius}"
        )

        self.initial_fuel_percent = int(initial_fuel_percent)
        assert 0 <= self.initial_fuel_percent <= 100, (
            f"initial_fuel_percent must be between 0 and 100, "
            f"but got {self.initial_fuel_percent}"
        )
        logger.info(
            f"Entering page for foraging at position={position}, "
            f"visible_radius={self.visible_radius}, "
            f"initial_fuel_percent={self.initial_fuel_percent}"
        )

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
            logger.info(f"Foraging result: {raw_answer}")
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
            # prompt=CustomPrompt(
            #     timeout=timeout,
            #     timeout_answer=timeout_answer,
            #     text="Please drag the icon you prefer on the right rectangle:",
            # ),
            prompt="Please drag the icon you prefer on the right rectangle:",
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
                    int(RNG.integers(0, WORLD_WIDTH)),
                    int(RNG.integers(0, WORLD_HEIGHT)),
                )  # <= modify depending on expected performance

        logger.info(f"Positions: {positions}")
        return positions


class UnityTestPage(UnityPage):  # derived from UnityQuestionPage
    def __init__(
        self,
        data: str,
        time_estimate: int,
    ):
        super().__init__(
            title="Unity test",
            resources="/static",
            contents=data,  # json.dumps(contents),
            debug=False,
            time_estimate=time_estimate,
            session_id="1",  # customize it -- trigger for unity to do stuff ; also can use the type
            game_container_width="960px",
            game_container_height="600px",
            label="unity_test",
        )

    def format_answer(self, raw_answer, **kwargs):
        logger.info(f"Unity raw answer: {raw_answer}")
        return raw_answer

    def metadata(self, **kwargs):
        # UnityPage.metadata() sets time_taken=None, which overwrites the client's value in
        # combined_metadata = {**metadata, **extra_metadata}. Use Unity's value or 0.0.
        out = super().metadata(**kwargs)
        client = kwargs.get("metadata") or {}
        tt = client.get("time_taken")
        out["time_taken"] = 0.0 if tt is None else tt
        logger.info(f"time_taken: {out['time_taken']}")
        return out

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
    reward_approximator = TilesQ(parameters=tiles_parameters)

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
            InfoPage(
                "This is all folks!",
                time_estimate=5,
            ),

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
                InfoPage(
                    f"{self.get_estimated_reward()}",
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

    def get_estimated_reward(self):
        self.reward_approximator.load(reward_approximator_path)
        commission_rate = self.participant.current_trial.definition['commission']
        investment_amount = self.get_investment()
        min_distances = self.get_min_distances()
        state = (commission_rate, investment_amount, *min_distances)
        reward = self.reward_approximator.predict(state, 0)
        return reward

    def get_min_distances(self):
        coordinates = self.get_coordinates() # Adapt according to code
        min_distances = [10, 10] # calculate
        return min_distances

    def get_coordinates(self):
        pass

    def get_investment(self):
        return 5

##########################################################################################
# Forager Trial
##########################################################################################
class ForagerTrial(RateTrialMixin, ImitationChainTrial):
    time_estimate = 320
    accumulate_answers = True
    visibility_investment_label = "visibility-investment"
    max_visible_radius = ForagingControl.MAX_VISIBLE_RADIUS

    with open("./static/map0.json") as f:
        coins = json.load(f)

    def show_trial(self, experiment, participant):
        current_coins = self.initialize_coins(participant)

        return join([
            InfoPage(
                Markup(
                    f"""
                    <h3>Current commission rate</h3>
                    <p>
                        The commission rate is
                        <strong>{self.definition['commission']}</strong>
                        ({round(self.get_commission_rate() * 100)}%).
                    </p>
                    <p>
                        This rate is applied only to the coins you collect in
                        this round. Your existing coins are not taxed.
                    </p>
                    """
                ),
                time_estimate=5,
            ),

            self.make_creation_debug_page(),

            CoinInvestmentPage(
                label=self.visibility_investment_label,
                current_coins=current_coins,
                max_investment=FORAGER_MAX_VISIBILITY_INVESTMENT,
                time_estimate=10,
            ),

            CodeBlock(
                lambda participant: self.save_visibility_investment(participant),
            ),
            PageMaker(
                lambda participant: self.make_foraging_page_after_investment(participant),
                time_estimate=10,
            ),
            PageMaker(
                lambda participant: self.make_round_summary_page(participant),
                time_estimate=10,
            ),
            # PageMaker(
            #     lambda participant: self.make_reward_page(participant),
            #     time_estimate=5,
            # ),
        ])

    def get_round_reward(self):
        # Forager: number of coins * (1 - commission)
        # Coordinator: commission * (total_coins / (2 * distance to closest coin)) + (total_coins / (2 * distance to closest coin))
        if "forager_round_outcome" not in self.vars:
            raise ValueError(
                "Cannot calculate round reward before forager_round_outcome "
                "has been saved."
            )
        return int(self.vars["forager_round_outcome"]["net_collected"])

    def get_commission_rate(self):
        return float(self.definition.get("commission", 0.5))

    def make_reward_page(self, participant):
        return ModularPage(
            label="reward",
            prompt=Markup(
                f"""
                <p>
                    Your reward, based on a commission rate of
                    <strong>{self.definition['commission']}</strong>,
                    is the following:
                </p>
                <p><strong>{self.get_round_reward()} coins</strong></p>
                """
            ),
            control=NullControl(),
            time_estimate=5,
        )

    def get_foraging_result(self, participant):
        result = participant.answer
        # for answers in reversed(participant.answer_accumulators):
        #     if "foraging" in answers:
        #         result = answers["foraging"]

        #         if not isinstance(result, dict):
        #             raise ValueError(
        #                 f"Expected foraging result to be a dict, but got: {result}"ß
        #             )

        #         return result

        # raise ValueError(
        #     "Could not find 'foraging' result in participant.answer_accumulators. "
        #     f"Current answer_accumulators: {participant.answer_accumulators}"
        # )
        return result

    def get_forager_id(self):
        if "forager_id" in self.vars:
            return self.vars["forager_id"]

        sibling_trials = (
            ForagerTrial.query
            .filter_by(
                network_id=self.network_id,
                node_id=self.node_id,
                failed=False,
            )
            .order_by(ForagerTrial.id)
            .all()
        )

        sibling_trial_ids = [trial.id for trial in sibling_trials]

        if self.id not in sibling_trial_ids:
            raise ValueError(
                f"Current ForagerTrial id={self.id} was not found among "
                f"sibling ForagerTrials: {sibling_trial_ids}"
            )

        forager_index = sibling_trial_ids.index(self.id)
        forager_id = str(forager_index + 1)

        if int(forager_id) > NUM_FORAGERS:
            raise ValueError(
                f"Assigned forager_id={forager_id}, but NUM_FORAGERS={NUM_FORAGERS}. "
                f"Sibling trial ids: {sibling_trial_ids}"
            )

        self.vars["forager_id"] = forager_id

        logger.info(
            f"Assigned ForagerTrial id={self.id} to forager_id={forager_id}. "
            f"Sibling trial ids: {sibling_trial_ids}"
        )

        return forager_id

    def get_assigned_positions_across_rounds(self):
        assert len(self.targets) == 1, (
            f"Expected exactly one coordinator target, "
            f"but got {len(self.targets)}: {self.targets}"
        )

        target = self.targets[0]
        creation = self.get_target_answer(target)
        forager_id = self.get_forager_id()

        position_rounds = {
            key: value
            for key, value in creation.items()
            if key.startswith("positions-")
        }

        assigned_positions = {}

        for round_label in sorted(
                position_rounds.keys(),
                key=lambda key: int(key.split("-")[1]),
        ):
            positions = position_rounds[round_label]

            if forager_id not in positions:
                raise ValueError(
                    f"Forager id '{forager_id}' not found in {round_label}: {positions}"
                )

            assigned_positions[round_label] = tuple(positions[forager_id])

        logger.info(
            f"Forager id={forager_id} received assigned positions across rounds: "
            f"{assigned_positions}"
        )

        return forager_id, assigned_positions, position_rounds

    def initialize_coins(self, participant):
        if not participant.var.has("forager_coins"):
            participant.var.set("forager_coins", FORAGER_INITIAL_COINS)

        trial_vars = participant.current_trial.vars

        if "starting_coins" not in trial_vars:
            current_coins = int(participant.var.forager_coins)
            trial_vars["starting_coins"] = current_coins
            trial_vars["current_coins"] = current_coins
            trial_vars["visibility_investment"] = 0

        return int(trial_vars["starting_coins"])

    def save_visibility_investment(self, participant):
        investment = None

        for answers in reversed(participant.answer_accumulators):
            if self.visibility_investment_label in answers:
                investment = answers[self.visibility_investment_label]
                break

        if investment is None:
            raise ValueError(
                f"Could not find '{self.visibility_investment_label}' in participant.answer_accumulators. "
                f"Current answer_accumulators: {participant.answer_accumulators}"
            )

        investment = int(investment)

        current_coins = int(participant.current_trial.vars["current_coins"])
        max_allowed = min(current_coins, FORAGER_MAX_VISIBILITY_INVESTMENT)

        if investment < 0 or investment > max_allowed:
            raise ValueError(
                f"Invalid visibility investment {investment}; expected 0-{max_allowed}."
            )

        remaining_coins = current_coins - investment

        participant.current_trial.vars["visibility_investment"] = investment
        participant.current_trial.vars["current_coins"] = remaining_coins
        participant.var.set("forager_coins", remaining_coins)

        logger.info(
            f"Saved visibility investment: investment={investment} coins, "
            f"starting_coins={current_coins}, remaining_coins={remaining_coins}"
        )

    def get_visibility_stats(self, participant):
        trial_vars = participant.current_trial.vars

        invested_coins = int(trial_vars.get("visibility_investment", 0))
        max_investment_coins = int(FORAGER_MAX_VISIBILITY_INVESTMENT)

        if max_investment_coins <= 0:
            raise ValueError(
                f"FORAGER_MAX_VISIBILITY_INVESTMENT must be positive, "
                f"but got {max_investment_coins}"
            )

        investment_percentage = invested_coins / max_investment_coins

        visible_radius = int(
            self.max_visible_radius * investment_percentage + 0.5
        )
        visible_radius = max(
            0,
            min(visible_radius, self.max_visible_radius),
        )

        visible_side_length = visible_radius * 2 + 1
        visible_tiles = visible_side_length ** 2

        return {
            "invested_coins": invested_coins,
            "max_investment_coins": max_investment_coins,
            "investment_percentage": investment_percentage,
            "visible_radius": visible_radius,
            "visible_side_length": visible_side_length,
            "visible_tiles": visible_tiles,
        }

    def make_foraging_page_after_investment(self, participant):
        forager_id, assigned_positions, _ = (
            self.get_assigned_positions_across_rounds()
        )

        round_label = "positions-0"

        if round_label not in assigned_positions:
            raise ValueError(
                f"Could not find assigned position for {round_label}. "
                f"Available rounds: {assigned_positions}"
            )

        assigned_position = assigned_positions[round_label]

        stats = self.get_visibility_stats(participant)

        visible_radius = stats["visible_radius"]
        visible_side_length = stats["visible_side_length"]
        visible_tiles = stats["visible_tiles"]
        invested_coins = stats["invested_coins"]
        initial_fuel_percent = 100

        logger.info(
            f"Creating dynamic foraging page: "
            f"forager_id={forager_id}, "
            f"assigned_position={assigned_position}, "
            f"invested_coins={invested_coins}, "
            f"initial_fuel_percent={initial_fuel_percent}, "
            f"visible_radius={visible_radius}, "
            f"visible_region={visible_side_length}x{visible_side_length}"
        )

        return[
            UnityTestPage(
                data=self.get_foraging_data(
                    coins=self.coins,
                    starting_location=assigned_position,
                    initial_fuel_percentage=invested_coins / 10 * 100, # <--- TO BE CHANGED
                ),
                time_estimate=10,
            ),
            PageMaker(
                lambda participant: InfoPage(
                    content=Markup(
                        f"<p>Score: {participant.answer.get('score') if participant.answer else None}</p>"
                        "<br>"
                        f"<p>Coins: {participant.answer.get('coins') if participant.answer else None}</p>"
                    ),
                    time_estimate=10,
                ),
                time_estimate=10,
            ),
        ]             
    
    def get_foraging_data(self, coins, starting_location, initial_fuel_percentage):
        data = {
            "coins": str(coins),
            "starting_location": str(list(starting_location)),
            "initial_fuel_percentage": str(initial_fuel_percentage),
        }
        logger.info(f"Foraging data: {data}")
        return data
        # return ModularPage(
        #     label="foraging",
        #     prompt=Markup(
        #         f"""
        #         <p>
        #             Visibility investment: <strong>{invested_coins}</strong> coins<br>
        #             Visible region: <strong>{visible_side_length} × {visible_side_length}</strong>
        #             ({visible_tiles} tiles)<br>
        #             Movement fuel available: <strong>{initial_fuel_percent}%</strong>
        #         </p>
        #         """
        #     ),
        #     control=ForagingControl(
        #         position=assigned_position,
        #         visible_radius=visible_radius,
        #         initial_fuel_percent=initial_fuel_percent,
        #         coins=self.coins,
        #         max_gear=3,
        #         context=self.context,
        #     ),
        #     time_estimate=self.time_estimate,
        # )

    def make_round_summary_page(self, participant):
        forager_id, assigned_positions, _ = (
            self.get_assigned_positions_across_rounds()
        )

        assigned_position = assigned_positions["positions-0"]
        stats = self.get_visibility_stats(participant)
        result = self.get_foraging_result(participant)

        starting_coin_units = int(
            participant.current_trial.vars["starting_coins"]
        )
        invested_coin_units = stats["invested_coins"]

        visibility_cost_percent = round(
            stats["investment_percentage"] * 100
        )

        initial_movement_fuel_percent = result[
            "initial_movement_fuel_percent"
        ]
        movement_fuel_spent_percent = result[
            "movement_fuel_spent_percent"
        ]
        final_fuel_percent = result["final_fuel_percent"]

        visible_side_length = result["visible_side_length"]
        steps_taken = result["steps_taken"]
        coins_collected = len(result["coins_foraged"])
        final_position = tuple(result["final_position"])
        coins_after_investment = int(
            participant.current_trial.vars["current_coins"]
        )
        commission_rate = float(self.definition.get("commission", 0))
        tax_paid = int(coins_collected * commission_rate)
        net_collected = coins_collected - tax_paid

        if "forager_round_outcome" not in participant.current_trial.vars:
            ending_coin_units = coins_after_investment + net_collected
            outcome = {
                "forager_id": forager_id,
                "commission_rate": commission_rate,
                "starting_coins": starting_coin_units,
                "visibility_investment": invested_coin_units,
                "coins_after_investment": coins_after_investment,
                "coins_collected": coins_collected,
                "tax_paid": tax_paid,
                "net_collected": net_collected,
                "ending_coins": ending_coin_units,
                "steps_taken": steps_taken,
                "final_position": list(final_position),
                "visible_side_length": visible_side_length,
            }
            participant.current_trial.vars["forager_round_outcome"] = outcome
            participant.current_trial.vars["coins_collected"] = coins_collected
            participant.current_trial.vars["tax_paid"] = tax_paid
            participant.current_trial.vars["net_collected"] = net_collected
            participant.current_trial.vars["ending_coins"] = ending_coin_units
            participant.var.set("forager_coins", ending_coin_units)
        else:
            outcome = participant.current_trial.vars["forager_round_outcome"]
            tax_paid = int(outcome["tax_paid"])
            net_collected = int(outcome["net_collected"])
            ending_coin_units = int(outcome["ending_coins"])

        logger.info(
            f"Round summary: forager_id={forager_id}, "
            f"assigned_position={assigned_position}, "
            f"invested_coins={invested_coin_units}/{starting_coin_units}, "
            f"commission_rate={commission_rate}, "
            f"tax_paid={tax_paid}, "
            f"net_collected={net_collected}, "
            f"coins_after_investment={coins_after_investment}, "
            f"ending_coins={ending_coin_units}, "
            f"steps_taken={steps_taken}, "
            f"coins_collected={coins_collected}, "
            f"final_position={final_position}"
        )

        return ModularPage(
            label="round-summary",
            prompt=RoundSummaryPrompt(
                assigned_position=assigned_position,
                visible_side_length=visible_side_length,
                visibility_cost_percent=visibility_cost_percent,
                invested_coin_units=invested_coin_units,
                starting_coin_units=starting_coin_units,
                coins_after_investment=coins_after_investment,
                commission_rate=commission_rate,
                tax_paid=tax_paid,
                net_collected=net_collected,
                ending_coin_units=ending_coin_units,
                initial_movement_fuel_percent=initial_movement_fuel_percent,
                movement_fuel_spent_percent=movement_fuel_spent_percent,
                final_fuel_percent=final_fuel_percent,
                steps_taken=steps_taken,
                coins_collected=coins_collected,
                final_position=final_position,
            ),
            control=PushButtonControl(
                labels=["Continue"],
                choices=["continue"],
            ),
            time_estimate=10,
        )

    # temporary debug page, remove before final deployment
    def make_creation_debug_page(self):
        forager_id, assigned_positions, all_position_rounds = (
            self.get_assigned_positions_across_rounds()
        )

        assigned_sections = []

        for round_label, position in assigned_positions.items():
            assigned_sections.append(
                f"""
                <div style="
                    margin-bottom: 12px;
                    padding: 12px;
                    background: #eef6ff;
                    border: 1px solid #b7d7f5;
                    border-radius: 6px;
                ">
                    <strong>{round_label}</strong><br>
                    Assigned starting position: {position}
                </div>
                """
            )

        html = f"""
        <h3>Forager Position Assignment Debug Page</h3>

        <p>
            This page checks whether one forager keeps the same identity
            and receives its own coordinator-assigned position in every round.
        </p>

        <hr>

        <p><strong>Your forager ID:</strong> {forager_id}</p>

        <h4>Your assigned positions across rounds</h4>

        {''.join(assigned_sections)}

        <hr>

        <details>
            <summary>Show all coordinator position assignments</summary>
            <pre style="
                text-align: left;
                background: #f4f4f4;
                padding: 16px;
                border-radius: 6px;
                margin-top: 12px;
            ">{json.dumps(all_position_rounds, indent=2, default=str)}</pre>
        </details>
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
        # include_previous_iteration=True,
        include_previous_iteration=False,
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
                RNG.choice(POWER_ROLES),
            )
        ),
        # Start the game with trial maker
        get_trial_maker()
    )
