"""
tests/test_ability_costs.py
Testes unitários para extração de custos de habilidade (extract_ability_costs).
"""

import os
import pytest
from scripts.extract_ability_costs import extract_ability_costs


def test_extract_direct_ability_cost(tmp_path):
    card_obj_dir = tmp_path / "Classes" / "CardObjects"
    card_obj_dir.mkdir(parents=True)
    php_code = """<?php
class hammer_test extends Card {
    function AbilityCost() {
        return 4;
    }
}
"""
    (card_obj_dir / "TestCards.php").write_text(php_code, encoding="utf-8")
    costs = extract_ability_costs(str(tmp_path))
    assert costs.get("hammer_test") == 4


def test_extract_delegated_ability_cost(tmp_path):
    card_obj_dir = tmp_path / "Classes" / "CardObjects"
    card_obj_dir.mkdir(parents=True)
    php_code = """<?php
class vyle_base extends Card {
    function AbilityCost() {
        return 2;
    }
}

class vyle extends Card {
    function __construct($cardID, $controller) {
        $this->baseCard = new vyle_base($this->cardID, $this->controller);
    }
}

class vyle_catalyst_of_collapse extends Card {
    function __construct($cardID, $controller) {
        $this->baseCard = new vyle_base($this->cardID, $this->controller);
    }
}
"""
    (card_obj_dir / "VyleCards.php").write_text(php_code, encoding="utf-8")
    costs = extract_ability_costs(str(tmp_path))
    assert costs.get("vyle_base") == 2
    assert costs.get("vyle") == 2
    assert costs.get("vyle_catalyst_of_collapse") == 2


def test_extract_ternary_ability_cost(tmp_path):
    card_obj_dir = tmp_path / "Classes" / "CardObjects"
    card_obj_dir.mkdir(parents=True)
    php_code = """<?php
class saber_parenthesized extends Card {
    function AbilityCost($abilityType = "A") {
        return ($abilityType == "A" ? 1 : 0);
    }
}

class saber_unparenthesized extends Card {
    function AbilityCost($abilityType = "A") {
        return $abilityType == "A" ? 3 : 0;
    }
}
"""
    (card_obj_dir / "SaberCards.php").write_text(php_code, encoding="utf-8")
    costs = extract_ability_costs(str(tmp_path))
    assert costs.get("saber_parenthesized") == 1
    assert costs.get("saber_unparenthesized") == 3


def test_extract_live_talishar_integration():
    if not os.path.exists("Talishar"):
        pytest.skip("Diretório Talishar não encontrado")
    costs = extract_ability_costs("Talishar")
    assert len(costs) >= 300
    assert costs.get("hammerhead_harpoon_cannon") == 4
    assert costs.get("romping_club") == 2
    assert costs.get("tectonic_plating") == 1
    assert costs.get("cintari_saber") == 1
