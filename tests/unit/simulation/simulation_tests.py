import logging
import os
import tempfile
import unittest
from unittest.mock import patch

import pandas as pd
import roadrunner as rr
import yaml

from tests.conf import TEST_MODELS_PATH, TEST_SCENARIOS_PATH
from sbmlpbkutils.simulation.definitions import (
    DistributionParameter,
    DosingEvent,
    EventSpec,
    InitialState,
    ModelInstance,
    Output,
    Scenario,
    SteadyStateSetup,
)
from sbmlpbkutils.simulation.units import AmountUnit, TimeUnit
from sbmlpbkutils.simulation.simulation import (
    load_config,
    run_scenario,
    repeated_continuous,
    events_single_bolus,
    events_repeated_bolus,
    events_single_continuous,
    dosing_events_to_eventspecs,
    create_rr_events,
)

class RepeatedContinuousTests(unittest.TestCase):

    def test_basic_repeated_continuous(self):
        event = DosingEvent(
            type="repeated_continuous",
            target="X",
            amount=5.0,
            time=10.0,
            duration=2.0,
            interval=24.0,
        )
        specs = repeated_continuous(event, 1.0, 1.0, None)
        self.assertEqual(len(specs), 2)
        self.assertEqual(specs[0].target, "X")
        self.assertEqual(specs[0].trigger, "time >= 10.0 && time % 24.0 > 10.0")
        self.assertEqual(specs[0].assignment, "X + 5.0")
        self.assertEqual(specs[1].target, "X")
        self.assertEqual(specs[1].trigger, "time > 12.0 && time % 24.0 > 12.0")
        self.assertEqual(specs[1].assignment, "0")

    def test_repeated_continuous_with_until(self):
        event = DosingEvent(
            type="repeated_continuous",
            target="Y",
            amount=2.0,
            time=5.0,
            duration=1.5,
            interval=4.0,
            until=20.0,
        )
        specs = repeated_continuous(event, 1.0, 1.0, None)
        self.assertEqual(len(specs), 2)
        self.assertEqual(specs[0].trigger, "time >= 5.0 && time % 4.0 > 5.0 && time < 20.0")
        self.assertEqual(specs[1].trigger, "time > 6.5 && time % 4.0 > 6.5 && time <= 21.5")

    def test_repeated_continuous_with_target_mappings(self):
        event = DosingEvent(
            type="repeated_continuous",
            target="X",
            amount=3.0,
            time=0.0,
            duration=1.0,
            interval=5.0,
        )
        mappings = {"X": "comp_X"}
        specs = repeated_continuous(event, 1.0, 1.0, mappings)
        self.assertEqual(specs[0].target, "comp_X")
        self.assertEqual(specs[1].target, "comp_X")

    def test_repeated_continuous_with_adjustment(self):
        event = DosingEvent(
            type="repeated_continuous",
            target="X",
            amount=4.0,
            time=2.0,
            duration=3.0,
            interval=10.0,
            adjustment="BW",
        )
        specs = repeated_continuous(event, 1.0, 1.0, None)
        self.assertEqual(specs[0].assignment, "X + BW * 4.0")

    def test_repeated_continuous_with_adjustment_and_mappings(self):
        event = DosingEvent(
            type="repeated_continuous",
            target="X",
            amount=4.0,
            time=2.0,
            duration=3.0,
            interval=10.0,
            adjustment="BW",
        )
        mappings = {"X": "comp_X", "BW": "body_weight"}
        specs = repeated_continuous(event, 1.0, 1.0, mappings)
        self.assertEqual(specs[0].assignment, "comp_X + body_weight * 4.0")

    def test_repeated_continuous_with_unit_multipliers(self):
        event = DosingEvent(
            type="repeated_continuous",
            target="X",
            amount=1.0,
            time=1.0,
            duration=0.5,
            interval=2.0,
        )
        specs = repeated_continuous(event, 60.0, 1000.0, None)
        self.assertEqual(specs[0].trigger, "time >= 60.0 && time % 120.0 > 60.0")
        self.assertEqual(specs[1].trigger, "time > 90.0 && time % 120.0 > 90.0")
        self.assertEqual(specs[0].assignment, "X + 1000.0")

    def test_repeated_continuous_missing_duration_raises(self):
        event = DosingEvent(
            type="repeated_continuous",
            target="X",
            amount=1.0,
            time=0.0,
            interval=5.0,
        )
        with self.assertRaises(ValueError) as ctx:
            repeated_continuous(event, 1.0, 1.0, None)
        self.assertIn("duration", str(ctx.exception))

    def test_repeated_continuous_missing_interval_raises(self):
        event = DosingEvent(
            type="repeated_continuous",
            target="X",
            amount=1.0,
            time=0.0,
            duration=1.0,
        )
        with self.assertRaises(ValueError) as ctx:
            repeated_continuous(event, 1.0, 1.0, None)
        self.assertIn("interval", str(ctx.exception))

    def test_repeated_continuous_with_until_and_multipliers(self):
        event = DosingEvent(
            type="repeated_continuous",
            target="X",
            amount=1.0,
            time=1.0,
            duration=0.5,
            interval=2.0,
            until=10.0,
        )
        specs = repeated_continuous(event, 60.0, 1000.0, None)
        self.assertEqual(
            specs[0].trigger,
            "time >= 60.0 && time % 120.0 > 60.0 && time < 600.0"
        )
        self.assertEqual(
            specs[1].trigger,
            "time > 90.0 && time % 120.0 > 90.0 && time <= 630.0"
        )


class SingleBolusTests(unittest.TestCase):

    def test_basic_single_bolus(self):
        event = DosingEvent(
            type="single_bolus",
            target="X",
            amount=10.0,
            time=5.0,
        )
        specs = events_single_bolus(event, 1.0, 1.0, None)
        self.assertEqual(len(specs), 1)
        self.assertEqual(specs[0].target, "X")
        self.assertEqual(specs[0].trigger, "(time >= 5.0)")
        self.assertEqual(specs[0].assignment, "X + 10.0")

    def test_single_bolus_with_adjustment_and_mappings(self):
        event = DosingEvent(
            type="single_bolus",
            target="X",
            amount=5.0,
            time=2.0,
            adjustment="F",
        )
        mappings = {"X": "organ_X", "F": "bioavail"}
        specs = events_single_bolus(event, 1.0, 1.0, mappings)
        self.assertEqual(specs[0].target, "organ_X")
        self.assertEqual(specs[0].assignment, "organ_X + bioavail * 5.0")


class RepeatedBolusTests(unittest.TestCase):

    def test_basic_repeated_bolus(self):
        event = DosingEvent(
            type="repeated_bolus",
            target="X",
            amount=3.0,
            time=0.0,
            interval=6.0,
        )
        specs = events_repeated_bolus(event, 1.0, 1.0, None)
        self.assertEqual(len(specs), 1)
        self.assertEqual(specs[0].trigger, "time >= 0.0 && time % 6.0 == 0")

    def test_repeated_bolus_with_until(self):
        event = DosingEvent(
            type="repeated_bolus",
            target="X",
            amount=3.0,
            time=0.0,
            interval=6.0,
            until=24.0,
        )
        specs = events_repeated_bolus(event, 1.0, 1.0, None)
        self.assertEqual(specs[0].trigger, "time >= 0.0 && time % 6.0 == 0 && time < 24.0")

    def test_repeated_bolus_missing_interval_raises(self):
        event = DosingEvent(
            type="repeated_bolus",
            target="X",
            amount=1.0,
            time=0.0,
        )
        with self.assertRaises(ValueError) as ctx:
            events_repeated_bolus(event, 1.0, 1.0, None)
        self.assertIn("interval", str(ctx.exception))


class SingleContinuousTests(unittest.TestCase):

    def test_basic_single_continuous(self):
        event = DosingEvent(
            type="single_continuous",
            target="X",
            amount=2.0,
            time=5.0,
            duration=3.0,
        )
        specs = events_single_continuous(event, 1.0, 1.0, None)
        self.assertEqual(len(specs), 2)
        self.assertEqual(specs[0].trigger, "(time >= 5.0)")
        self.assertEqual(specs[0].assignment, "X + 2.0")
        self.assertEqual(specs[1].trigger, "(time >= 8.0)")
        self.assertEqual(specs[1].assignment, "0")

    def test_single_continuous_missing_duration_raises(self):
        event = DosingEvent(
            type="single_continuous",
            target="X",
            amount=1.0,
            time=0.0,
        )
        with self.assertRaises(ValueError) as ctx:
            events_single_continuous(event, 1.0, 1.0, None)
        self.assertIn("duration", str(ctx.exception))


class DosingEventDispatchTests(unittest.TestCase):

    def test_dispatch_repeated_continuous(self):
        event = DosingEvent(
            type="repeated_continuous",
            target="X",
            amount=1.0,
            time=0.0,
            duration=1.0,
            interval=4.0,
        )
        specs = dosing_events_to_eventspecs(event, 1.0, 1.0, None)
        self.assertEqual(len(specs), 2)

    def test_dispatch_single_bolus(self):
        event = DosingEvent(type="single_bolus", target="X", amount=1.0, time=0.0)
        specs = dosing_events_to_eventspecs(event, 1.0, 1.0, None)
        self.assertEqual(len(specs), 1)

    def test_dispatch_repeated_bolus(self):
        event = DosingEvent(
            type="repeated_bolus", target="X", amount=1.0, time=0.0, interval=4.0
        )
        specs = dosing_events_to_eventspecs(event, 1.0, 1.0, None)
        self.assertEqual(len(specs), 1)

    def test_dispatch_single_continuous(self):
        event = DosingEvent(
            type="single_continuous", target="X", amount=1.0, time=0.0, duration=2.0
        )
        specs = dosing_events_to_eventspecs(event, 1.0, 1.0, None)
        self.assertEqual(len(specs), 2)

    def test_dispatch_unknown_type_raises(self):
        event = DosingEvent(type="unknown", target="X", amount=1.0, time=0.0)
        with self.assertRaises(ValueError) as ctx:
            dosing_events_to_eventspecs(event, 1.0, 1.0, None)
        self.assertIn("Unknown dose_type", str(ctx.exception))


class CreateRREventsTests(unittest.TestCase):

    def test_multiple_events(self):
        events = [
            DosingEvent(
                type="single_bolus", target="X", amount=5.0, time=0.0
            ),
            DosingEvent(
                type="repeated_continuous",
                target="Y",
                amount=2.0,
                time=10.0,
                duration=1.0,
                interval=6.0,
            ),
        ]
        specs = create_rr_events(events, 1.0, 1.0, None)
        self.assertEqual(len(specs), 3)  # 1 bolus + 2 continuous event specs

    def test_empty_events(self):
        specs = create_rr_events([], 1.0, 1.0, None)
        self.assertEqual(specs, [])


class RunScenarioCustomOutputTests(unittest.TestCase):

    def _run(self, target_mappings, outputs, compute_stats=False):
        instance = ModelInstance(
            id="simple_oral",
            label="simple_oral",
            model_path=os.path.join(TEST_MODELS_PATH, "simple_oral", "simple_oral.annotated.sbml"),
            param_file=os.path.join(TEST_MODELS_PATH, "simple_oral", "simple_oral.params.csv"),
            target_mappings=target_mappings,
        )
        scenario = Scenario(
            id="custom",
            label="custom",
            duration=2,
            evaluation_resolution=4,
            initial_states=None,
            parameters=None,
            dosing_events=[
                DosingEvent(type="single_bolus", target="AGut", amount=1.0, time=0.0)
            ],
            outputs=[Output(id=o, output=o) for o in outputs],
            reference_data=None,
            time_unit=TimeUnit.DAY,
            amount_unit=AmountUnit.MICROGRAMS,
        )
        with tempfile.TemporaryDirectory() as tmp:
            out_file = os.path.join(tmp, "out.csv")
            run_scenario(
                instance, scenario, out_file, True, logging.getLogger(),
                compute_stats=compute_stats,
            )
            results = pd.read_csv(out_file)
            stats = (
                pd.read_csv(out_file.replace(".csv", "_stats.csv"))
                if compute_stats else None
            )
        return results, stats

    def test_expression_output_is_computed(self):
        results, _ = self._run(
            {"ATotal": "ABlood + ALiver + ARest + AGut + AUrine"},
            ["ABlood", "ALiver", "ARest", "AGut", "AUrine", "ATotal"],
        )
        expected = results[["ABlood", "ALiver", "ARest", "AGut", "AUrine"]].sum(axis=1)
        pd.testing.assert_series_equal(
            results["ATotal"], expected, check_names=False, atol=1e-9
        )

    def test_expression_operators(self):
        results, _ = self._run(
            {
                "Diff": "AGut - ABlood",
                "Prod": "2 * ABlood",
                "Ratio": "ABlood / (ABlood + ALiver + 1)",
            },
            ["AGut", "ABlood", "ALiver", "Diff", "Prod", "Ratio"],
        )
        pd.testing.assert_series_equal(
            results["Diff"], results["AGut"] - results["ABlood"],
            check_names=False, atol=1e-9,
        )
        pd.testing.assert_series_equal(
            results["Prod"], 2 * results["ABlood"], check_names=False, atol=1e-9
        )
        pd.testing.assert_series_equal(
            results["Ratio"],
            results["ABlood"] / (results["ABlood"] + results["ALiver"] + 1),
            check_names=False, atol=1e-9,
        )

    def test_plain_and_bracketed_mappings_still_selected(self):
        results, _ = self._run(
            {"CBlood": "[ABlood]"},
            ["ABlood", "CBlood"],
        )
        self.assertIn("[ABlood]", results.columns)
        self.assertNotIn("CBlood", results.columns)
        self.assertTrue((results["[ABlood]"] >= 0).all())
        self.assertGreater(results["[ABlood]"].max(), 0)

    def test_expression_output_included_in_stats(self):
        _, stats = self._run(
            {"ATotal": "ABlood + ALiver + ARest + AGut + AUrine"},
            ["ATotal"],
            compute_stats=True,
        )
        self.assertEqual(stats["output"].tolist(), ["ATotal"])
        self.assertAlmostEqual(stats["cmax"].iloc[0], 1.0, places=6)

    def test_null_mapping_is_skipped(self):
        results, _ = self._run({"Skipped": None}, ["ABlood", "Skipped"])
        self.assertIn("ABlood", results.columns)
        self.assertNotIn("Skipped", results.columns)


class ScenarioInitialStateTests(unittest.TestCase):

    def test_initial_amount_is_first_output_value(self):
        initial_amount = 100.0
        instance = ModelInstance(
            id="simple_oral",
            label="simple_oral",
            model_path=os.path.join(TEST_MODELS_PATH, "simple_oral", "simple_oral.annotated.sbml"),
            param_file=os.path.join(TEST_MODELS_PATH, "simple_oral", "simple_oral.params.csv"),
        )
        scenario = Scenario(
            id="initial_state",
            label="initial state",
            duration=1,
            evaluation_resolution=4,
            initial_states=[InitialState(target="ALiver", amount=initial_amount)],
            parameters=None,
            dosing_events=None,
            outputs=[Output(id="ALiver", output="ALiver")],
            reference_data=None,
            time_unit=TimeUnit.DAY,
            amount_unit=AmountUnit.MICROGRAMS,
        )
        with tempfile.TemporaryDirectory() as tmp:
            out_file = os.path.join(tmp, "out.csv")
            run_scenario(instance, scenario, out_file, True, logging.getLogger())
            results = pd.read_csv(out_file)

        self.assertAlmostEqual(results["ALiver"].iloc[0], initial_amount)


class SteadyStateScenarioTests(unittest.TestCase):

    def test_loads_steady_state_parameters_like_scenario_parameters(self):
        # Steady-state parameters use the same fixed and distribution forms
        # as scenario parameters.
        source = os.path.join(TEST_SCENARIOS_PATH, "oral_steady_state.yaml")
        with open(source, encoding="utf-8") as f:
            data = yaml.safe_load(f)
        data["scenarios"][0]["start_steady_state"]["parameters"] = {
            "Ka": 0.05,
            "BW": {"distribution": "constant", "value": 70},
        }

        with tempfile.TemporaryDirectory() as tmp:
            config_path = os.path.join(tmp, "config.yaml")
            with open(config_path, "w", encoding="utf-8") as f:
                yaml.safe_dump(data, f)
            setup = load_config(config_path).scenarios[0].start_steady_state

        self.assertEqual(setup.parameters["Ka"], 0.05)
        self.assertEqual(
            setup.parameters["BW"],
            DistributionParameter(distribution="constant", value=70),
        )

    def test_configured_max_duration_uses_scenario_time_units(self):
        # The configured limit is converted to model units, and search
        # proceeds by full steps.
        source = os.path.join(TEST_SCENARIOS_PATH, "oral_steady_state.yaml")
        with open(source, encoding="utf-8") as f:
            data = yaml.safe_load(f)
        data["scenarios"][0]["duration"] = 1
        data["scenarios"][0]["start_steady_state"]["max_duration"] = 1.5

        with tempfile.TemporaryDirectory() as tmp:
            config_path = os.path.join(tmp, "config.yaml")
            with open(config_path, "w", encoding="utf-8") as f:
                yaml.safe_dump(data, f)
            config = load_config(config_path)
            instance = config.model_instances[0]
            scenario = config.scenarios[0]
            self.assertEqual(scenario.start_steady_state.max_duration, 1.5)
            with patch(
                "sbmlpbkutils.simulation.simulation.check_steady_state",
                return_value=False,
            ) as check:
                with self.assertRaisesRegex(
                    RuntimeError,
                    r"within 36\.0 model time units.*current time: 48",
                ):
                    run_scenario(
                        instance, scenario, os.path.join(tmp, "out.csv"),
                        True, logging.getLogger(),
                    )
            self.assertEqual(check.call_count, 2)

    def test_default_max_duration_and_full_interval_at_limit(self):
        # Without a limit, the search defaults to ten scenario durations
        # and completes its last interval.
        config = load_config(os.path.join(TEST_SCENARIOS_PATH, "oral_steady_state.yaml"))
        scenario = config.scenarios[0]
        scenario.duration = 1
        self.assertIsNone(scenario.start_steady_state.max_duration)

        with tempfile.TemporaryDirectory() as tmp:
            with patch(
                "sbmlpbkutils.simulation.simulation.check_steady_state",
                return_value=False,
            ) as check:
                with self.assertRaisesRegex(
                    RuntimeError,
                    r"within 240 model time units.*current time: 264",
                ):
                    run_scenario(
                        config.model_instances[0], scenario, os.path.join(tmp, "out.csv"),
                        True, logging.getLogger(),
                    )
            self.assertEqual(check.call_count, 11)

    def test_convergence_in_full_interval_at_limit_succeeds(self):
        # Convergence in a full interval succeeds even when that interval
        # passes the configured limit.
        config = load_config(os.path.join(TEST_SCENARIOS_PATH, "oral_steady_state.yaml"))
        scenario = config.scenarios[0]
        scenario.start_steady_state.max_duration = 1

        with tempfile.TemporaryDirectory() as tmp:
            out_file = os.path.join(tmp, "out.csv")
            with patch(
                "sbmlpbkutils.simulation.simulation.check_steady_state",
                side_effect=[False, True],
            ) as check:
                run_scenario(config.model_instances[0], scenario, out_file, True, logging.getLogger())

        self.assertEqual(check.call_count, 2)
        # The second full interval reaches 2 days, beyond the 1-day limit.
        self.assertEqual(check.call_args_list[1].args[0][-1, 0], 48)

    def test_max_duration_must_be_positive_and_finite(self):
        # Reject zero, negative, non-finite, boolean, and non-numeric limits.
        for value in (0, -1, float("nan"), float("inf"), True, "2"):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, "max_duration"):
                    SteadyStateSetup(max_duration=value)

    def test_invalid_max_duration_in_yaml_is_not_silently_ignored(self):
        # Invalid YAML values must fail during config loading rather than be ignored.
        source = os.path.join(TEST_SCENARIOS_PATH, "oral_steady_state.yaml")
        with open(source, encoding="utf-8") as f:
            data = yaml.safe_load(f)
        data["scenarios"][0]["start_steady_state"]["max_duration"] = "invalid"
        with tempfile.TemporaryDirectory() as tmp:
            config_path = os.path.join(tmp, "config.yaml")
            with open(config_path, "w", encoding="utf-8") as f:
                yaml.safe_dump(data, f)
            with self.assertRaisesRegex(ValueError, "max_duration"):
                load_config(config_path)

    def test_nonconvergent_search_rejects_zero_model_time_step(self):
        # A step that rounds below one model time unit cannot advance the search.
        config = load_config(os.path.join(TEST_SCENARIOS_PATH, "oral_steady_state.yaml"))
        config.scenarios[0].start_steady_state.step = 0
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "steady-state step"):
                run_scenario(
                    config.model_instances[0], config.scenarios[0],
                    os.path.join(tmp, "out.csv"), True, logging.getLogger(),
                )

    def test_raises_when_steady_state_is_not_reached_within_max_duration(self):
        # A search that never converges raises once its maximum duration is exceeded.
        model_path = os.path.join(
            TEST_MODELS_PATH, "simple_oral", "simple_oral.annotated.sbml"
        )
        instance = ModelInstance(id="oral", label="oral", model_path=model_path)
        scenario = Scenario(
            id="steady_state_timeout",
            label="steady state timeout",
            duration=1,
            evaluation_resolution=24,
            initial_states=None,
            parameters=None,
            dosing_events=None,
            outputs=[
                Output(id=name, output=name)
                for name in ("AGut", "ABlood", "ALiver", "ARest", "AUrine")
            ],
            reference_data=None,
            time_unit=TimeUnit.HOUR,
            amount_unit=AmountUnit.MICROGRAMS,
            start_steady_state=SteadyStateSetup(tolerance=-1.0, step=10),
        )

        with tempfile.TemporaryDirectory() as tmp:
            out_file = os.path.join(tmp, "steady_state_timeout.csv")
            with self.assertRaisesRegex(
                RuntimeError,
                "Steady state was not reached within 10 model time units "
                "for scenario 'steady_state_timeout'",
            ):
                run_scenario(instance, scenario, out_file, True, logging.getLogger())

    def test_initialization_uses_species_amounts_not_output_order(self):
        # Compare against a reference to ensure species state is not indexed
        # by output order.
        model_path = os.path.join(
            TEST_MODELS_PATH, "simple_oral", "simple_oral.annotated.sbml"
        )
        instance = ModelInstance(id="oral", label="oral", model_path=model_path)
        scenario = Scenario(
            id="steady_state",
            label="steady state",
            duration=1,
            evaluation_resolution=24,
            initial_states=[InitialState(target="AGut", amount=100.0)],
            parameters=None,
            dosing_events=None,
            outputs=[Output(id=name, output=name) for name in ("AUrine", "AGut", "ABlood")],
            reference_data=None,
            time_unit=TimeUnit.DAY,
            amount_unit=AmountUnit.MICROGRAMS,
            start_steady_state=SteadyStateSetup(
                tolerance=100.0, step=1, exclude_species=["AUrine"]
            ),
        )
        reference = rr.RoadRunner(model_path)
        reference.setInitAmount("AGut", 100.0)
        reference.simulate(0, 24, 25, ["time", "AUrine", "AGut", "ABlood"])
        reference.model.setValue("AUrine", 0.0)
        expected = reference.simulate(1, 25, 25, ["time", "AUrine", "AGut", "ABlood"])

        with tempfile.TemporaryDirectory() as tmp:
            out_file = os.path.join(tmp, "oral_steady_state.csv")
            run_scenario(instance, scenario, out_file, True, logging.getLogger())
            results = pd.read_csv(out_file)

        for name in ("AUrine", "AGut", "ABlood"):
            self.assertAlmostEqual(results[name].iloc[0], expected[name][0], delta=1e-4)
            self.assertAlmostEqual(results[name].iloc[-1], expected[name][-1], delta=1e-4)

    def test_oral_model_starts_at_steady_state(self):
        # The steady-state fixture expects zero amounts for every recorded species.
        config = load_config(
            os.path.join(TEST_SCENARIOS_PATH, "oral_steady_state.yaml")
        )
        instance = config.model_instances[0]
        scenario = config.scenarios[0]

        with tempfile.TemporaryDirectory() as tmp:
            out_file = os.path.join(tmp, "oral_steady_state.csv")
            run_scenario(instance, scenario, out_file, True, logging.getLogger())
            results = pd.read_csv(out_file)

        self.assertEqual(
            results[["AGut", "ABlood", "ALiver", "ARest", "AUrine"]]
            .iloc[0]
            .tolist(),
            [0.0] * 5,
        )
        self.assertTrue(
            (results[["AGut", "ABlood", "ALiver", "ARest", "AUrine"]] == 0).all().all()
        )


class ScenarioDosingTests(unittest.TestCase):

    def test_single_bolus_uses_scenario_body_weight_adjustment(self):
        body_weight = 85.0
        dose_amount = 2.5
        dose_time = 0.5
        instance = ModelInstance(
            id="simple_oral",
            label="simple_oral",
            model_path=os.path.join(TEST_MODELS_PATH, "simple_oral", "simple_oral.annotated.sbml"),
            param_file=os.path.join(TEST_MODELS_PATH, "simple_oral", "simple_oral.params.csv"),
        )
        scenario = Scenario(
            id="adjusted_bolus",
            label="adjusted bolus",
            duration=1,
            evaluation_resolution=4,
            initial_states=None,
            parameters={"BW": body_weight},
            dosing_events=[
                DosingEvent(
                    type="single_bolus",
                    target="AGut",
                    amount=dose_amount,
                    time=dose_time,
                    adjustment="BW",
                )
            ],
            outputs=[Output(id="AGut", output="AGut")],
            reference_data=None,
            time_unit=TimeUnit.DAY,
            amount_unit=AmountUnit.MICROGRAMS,
        )
        with tempfile.TemporaryDirectory() as tmp:
            out_file = os.path.join(tmp, "out.csv")
            run_scenario(instance, scenario, out_file, True, logging.getLogger())
            results = pd.read_csv(out_file)

        amount_at_dosing = results.loc[results["time"] == dose_time, "AGut"].iloc[0]
        self.assertAlmostEqual(amount_at_dosing, body_weight * dose_amount)


class SimpleLifetimeSimulationTests(unittest.TestCase):

    def test_bw_at_reference_age_equals_reference_bw(self):
        age_start, age_ref, bw_ref = 2.0, 12.0, 40.0
        instance = ModelInstance(
            id="lifetime",
            label="lifetime",
            model_path=os.path.join(
                TEST_MODELS_PATH, "simple_lifetime", "simple_lifetime.annotated.sbml"
            ),
            param_file=os.path.join(
                TEST_MODELS_PATH, "simple_lifetime", "simple_lifetime.params.csv"
            )
        )
        scenario = Scenario(
            id="lifetime",
            label="lifetime",
            duration=(age_ref - age_start) * 365.25,
            evaluation_resolution=365,
            initial_states=None,
            parameters={
                "AgeInit": age_start,
                "AgeRef": age_ref,
                "BWRef": bw_ref
            },
            dosing_events=[
                DosingEvent(type="single_bolus", target="AGut", amount=1.0, time=0.0)
            ],
            outputs=[Output(id="Age", output="Age"), Output(id="BW", output="BW")],
            reference_data=None,
            time_unit=TimeUnit.DAY,
            amount_unit=AmountUnit.MICROGRAMS,
        )
        with tempfile.TemporaryDirectory() as tmp:
            out_file = os.path.join(tmp, "out.csv")
            run_scenario(instance, scenario, out_file, True, logging.getLogger())
            results = pd.read_csv(out_file)

        self.assertAlmostEqual(results["Age"].iloc[-1], age_ref, places=3)
        self.assertAlmostEqual(results["BW"].iloc[-1], bw_ref, places=3)


class EventSpecDataclassTests(unittest.TestCase):

    def test_event_spec_creation(self):
        spec = EventSpec(target="X", trigger="time >= 5.0", assignment="X + 10.0")
        self.assertEqual(spec.target, "X")
        self.assertEqual(spec.trigger, "time >= 5.0")
        self.assertEqual(spec.assignment, "X + 10.0")


if __name__ == '__main__':
    unittest.main()
