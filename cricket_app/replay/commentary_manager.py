"""Replay commentary manager for REAL CRICKET 2026."""

from __future__ import annotations

from typing import Dict


class CommentaryManager:
    """Produces synchronized English/Hindi/Nepali replay commentary lines."""

    TEMPLATES: Dict[str, Dict[str, str]] = {
        "six": {
            "en": "Instant Replay: {batter} launches {bowler} high over the rope for a colossal SIX!",
            "hi": "रीप्ले: {batter} ने {bowler} की गेंद पर शानदार छक्का जड़ा!",
            "ne": "रिप्ले: {batter} ले {bowler} को बलमा भव्य छक्का प्रहार गरे!",
        },
        "four": {
            "en": "Instant Replay: Crisp timing from {batter} — races away for FOUR!",
            "hi": "रीप्ले: {batter} का बेहतरीन शॉट, गेंद चार रन के लिए सीमा रेखा पार!",
            "ne": "रिप्ले: {batter} को उत्कृष्ट शट, चौका!",
        },
        "wicket": {
            "en": "Instant Replay: Big breakthrough! {bowler} sends {batter} back!",
            "hi": "रीप्ले: बड़ा विकेट! {bowler} ने {batter} को पवेलियन भेजा!",
            "ne": "रिप्ले: ठूलो विकेट! {bowler} ले {batter} लाई आउट गरे!",
        },
        "hat_trick": {
            "en": "HAT-TRICK REPLAY! Three in three legal balls for {bowler}!",
            "hi": "हैट-ट्रिक रीप्ले! {bowler} के लगातार तीन गेंदों पर तीन विकेट!",
            "ne": "ह्याट्रिक रिप्ले! {bowler} ले लगातार तीन बलमा तीन विकेट लिए!",
        },
        "final_winning_moment": {
            "en": "NPL GRAND FINAL WINNING MOMENT! Slow-motion look at history being made!",
            "hi": "NPL ग्रैंड फाइनल का विजयी पल! स्लो-मोशन में देखें ऐतिहासिक जीत!",
            "ne": "NPL ग्रान्ड फाइनलको विजयी क्षण! स्लो-मोशनमा हेर्नुहोस् ऐतिहासिक जित!",
        },
        "drs_review": {
            "en": "Official Third Umpire DRS Review: Checking UltraEdge and Hawk-Eye ball tracking.",
            "hi": "थर्ड अंपायर DRS रिव्यू: अल्ट्रा-एज और हॉक-आई की जांच जारी।",
            "ne": "थर्ड अम्पायर DRS रिभ्यू: अल्ट्रा-एज र हक-आई जाँच हुँदै।",
        },
    }

    def generate(self, event_type: str, batter: str = "Batter", bowler: str = "Bowler") -> Dict[str, str]:
        key = event_type if event_type in self.TEMPLATES else ("wicket" if event_type in {"caught", "bowled", "lbw", "stumped", "run out", "hit wicket"} else "six")
        tpl = self.TEMPLATES[key]
        return {
            lang: text.format(batter=batter, bowler=bowler)
            for lang, text in tpl.items()
        }
