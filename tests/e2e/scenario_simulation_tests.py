import unittest
import os
import pandas as pd
from parameterized import parameterized

from tests.helpers import create_console_logger
from tests.conf import TEST_OUTPUT_PATH, TEST_SCENARIOS_PATH
from sbmlpbkutils import run_config, load_config, plot_simulation_results

class ScenarioSimulationTests(unittest.TestCase):

    def setUp(self):
        self.out_path = os.path.join(TEST_OUTPUT_PATH, 'scenarios')
        os.makedirs(self.out_path, exist_ok=True)

    @parameterized.expand([
        ("dermal.yaml"),
        ("inhalation.yaml"),
        ("lifetime.yaml"),
        ("liver.yaml"),
        ("oral.yaml"),
        ("custom_outputs.yaml"),
        ("distribution.yaml"),
        ("oral_steady_state.yaml")
    ])
    def test_simulation_scenarios(self, filename):
        # Get file path from filename
        file_path = os.path.join(TEST_SCENARIOS_PATH, filename)

        # Load config
        config = load_config(file_path)

        # Create output directory if it does not exist
        out_path = os.path.join(self.out_path, config.id)
        os.makedirs(out_path, exist_ok=True)

        # Run simulations
        logger = create_console_logger()
        run_config(
            config = config,
            out_path = out_path,
            force_recompute = True,
            logger = logger,
            compute_stats=True,
        )

        if filename == "custom_outputs.yaml":
            results = pd.read_csv(
                os.path.join(out_path, f"{config.scenarios[0].id}_simple_oral.csv")
            )
            self.assertIn("ATotal", results.columns)
            self.assertTrue((results["ATotal"] + 1e-9 >= results["ABlood"]).all())

        # Plot results
        plot_simulation_results(
            config = config,
            out_path = out_path,
            plot_stats = True,
            output_format = 'svg'
        )

        # Plot results with combined outputs
        plot_simulation_results(
            config = config,
            out_path = out_path,
            plot_reference_comparison = False,
            combine_outputs = True,
            ncols_combined = 2,
            plot_stats = True,
            output_format = 'png'
        )

        # Plot results with combined outputs
        plot_simulation_results(
            config = config,
            out_path = out_path,
            plot_reference_comparison = False,
            combine_outputs = True,
            ncols_combined = 2,
            plot_stats = True,
            output_format = 'svg'
        )
