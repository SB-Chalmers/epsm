EPSM API reference
==================

Start with the `README <https://github.com/SB-Chalmers/epsm#readme>`_ and the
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
   :members: check, apply

.. autoclass:: epsm.StagedPackage
   :members: check

Results
-------

.. autoclass:: epsm.Results
   :members: latest, for_engine, for_current_state

.. autoclass:: epsm.Evaluation
   :members: summary, annual_energy, save_bundle, load_bundle, to_dict, from_dict

.. autoclass:: epsm.EnergyResult
   :members: summary, complete, annual_delivered_energy_kwh, annual_delivered_energy_kwh_m2, space_heating_demand_kwh_m2, floor_areas

.. autoclass:: epsm.EvaluationCache
   :members: get, put

.. autofunction:: epsm.load_bundle_metadata

.. autofunction:: epsm.evaluation_identity

Archetypes
----------

.. autoclass:: epsm.ArchetypeApplicationReport
   :members: summary, to_dict, from_dict

Checks before and after a run
-----------------------------

.. autofunction:: epsm.preflight

.. autofunction:: epsm.output_requirements

.. autofunction:: epsm.output_capabilities

.. autofunction:: epsm.validate_outputs

Logging
-------

.. autofunction:: epsm.configure_logging

.. autofunction:: epsm.reset_logging
