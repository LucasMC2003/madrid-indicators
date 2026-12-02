from engine.export.metadata import ATTRIBUTIONS, PARAMETERS
from engine.indicators.two_step_fca import E2SFCAParams


def test_manifest_parameters_publish_every_e2sfca_weight():
    params = E2SFCAParams()

    assert PARAMETERS["bed_weight"] == params.bed_weight
    assert PARAMETERS["class_bonus_weight"] == params.class_bonus_weight
    assert PARAMETERS["class_bonus_general"] == params.class_bonus["Hospitales Generales"]
    assert (
        PARAMETERS["class_bonus_mental_health"]
        == params.class_bonus["Hospitales de salud mental y tratamiento de toxicomanías"]
    )
    assert PARAMETERS["class_bonus_other"] == params.class_bonus["default"]
    for ownership, factor in params.ownership_factor.items():
        assert PARAMETERS[f"ownership_factor_{ownership}"] == factor


def test_parameters_stay_flat_for_the_frozen_manifest_schema():
    assert all(isinstance(value, float | int | str) for value in PARAMETERS.values())


def test_comunidad_de_madrid_credit_follows_its_reuse_terms():
    """Reuse terms ask for "Fuente de los datos: Comunidad de Madrid" plus the date of the data."""
    credit = next(a for a in ATTRIBUTIONS if a.source == "Comunidad de Madrid")

    assert credit.text.startswith("Fuente de los datos: Comunidad de Madrid")
    assert "03-06-2024" in credit.text


def test_catastro_credit_follows_the_bulk_download_licence():
    """Licence-tipo, Resolución DGC 23-03-2011, clause 12: cite the DGC and the date (docs/LICENSING.md)."""
    credit = next(a for a in ATTRIBUTIONS if a.source == "Catastro")

    assert credit.text.startswith("Fuente: Dirección General del Catastro (Ministerio de Hacienda)")
    assert "17-01-2025" in credit.text
    assert "23-03-2011" in credit.licence
    assert credit.url.endswith("res_230311.pdf")
