EPSM API reference
==================

Start with the `README <https://github.com/SB-Chalmers/epsm#readme>`_, the
`tutorial <https://github.com/SB-Chalmers/epsm/blob/main/docs/tutorial.md>`_ and the
`worked notebooks <https://github.com/SB-Chalmers/epsm/tree/main/examples>`_.
Use this reference when you need the details of an input, result or operation.
Objects re-exported from EPSM Core, Data and LCA are documented in those packages.

Buildings and portfolios
------------------------

.. autoclass:: epsm.Building
   :members: check, evaluate, simulate, apply_archetype, from_record, compare, to_dict, from_dict

.. autoclass:: epsm.Portfolio
   :members: from_archetypes, from_stock, check, evaluate

.. autofunction:: epsm.sample

.. autoclass:: epsm.sample.Sample
   :members: attribution

Renovation packages
-------------------

.. autoclass:: epsm.RenovationPackage
   :members: standard, check, apply

.. autoclass:: epsm.StagedPackage
   :members: check

Portfolio results
-----------------

``Portfolio.evaluate`` returns these: one row per building, package and stage.

.. autoclass:: epsm.portfolio_results.PortfolioResults
   :members: table, plot, export, to_dataframe, filter, limits

Results of one building
-----------------------

.. autoclass:: epsm.results.Results
   :members: latest, for_engine, for_current_state

.. autoclass:: epsm.results.Evaluation
   :members: summary, annual_energy, save_bundle, load_bundle, to_dict, from_dict

.. autoclass:: epsm.results.EnergyResult
   :members: summary, complete, annual_delivered_energy_kwh, annual_delivered_energy_kwh_m2, space_heating_demand_kwh_m2, floor_areas

.. autoclass:: epsm.cache.EvaluationCache
   :members: get, put

.. autofunction:: epsm.io.load_bundle_metadata

.. autofunction:: epsm.provenance.evaluation_identity

Archetypes
----------

.. autoclass:: epsm.archetypes.ArchetypeApplicationReport
   :members: summary, to_dict, from_dict

Checks before and after a run
-----------------------------

.. autofunction:: epsm.requirements.preflight

.. autofunction:: epsm.requirements.output_requirements

.. autofunction:: epsm.requirements.output_capabilities

.. autofunction:: epsm.requirements.validate_outputs

Logging
-------

.. autofunction:: epsm.configure_logging

.. autofunction:: epsm.reset_logging
