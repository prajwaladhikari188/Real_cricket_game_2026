"""Bilingual Hindi, Nepali, and English live cricket commentary generator."""

from __future__ import annotations

import random

SHOT_HI = {
    1: "सीधी ड्राइव",
    2: "शानदार कवर ड्राइव",
    3: "करारा पुल शॉट",
    4: "लाजवाब स्क्वायर कट",
    5: "ऊंचा स्लॉग स्वीप",
    6: "सधा हुआ डिफेंस",
}

SHOT_NE = {
    1: "सीधा ड्राइभ",
    2: "शानदार कभर ड्राइभ",
    3: "दमदार पुल शट",
    4: "चतुराइपूर्ण स्क्वायर कट",
    5: "गगनचुम्बी स्लग स्विप",
    6: "बलियो डिफेन्स",
}

DELIVERY_HI = {
    1: "सटीक यॉर्कर",
    2: "कसी हुई गुड लेंथ गेंद",
    3: "तेज़ बाउंसर",
    4: "बाहर निकलती आउटस्विंगर",
    5: "घूमती हुई ऑफ-स्पिन",
    6: "चालाक स्लोअर कटर",
}

DELIVERY_NE = {
    1: "सटिक योर्कर",
    2: "कसिलो गुड लेन्थ बल",
    3: "तीखो बाउन्सर",
    4: "बाहिर निस्कने आउटस्विङ्गर",
    5: "घुम्ने अफ-स्पिन",
    6: "चतुर स्लोअर कटर",
}


def format_dual(ne_text: str, hi_text: str) -> str:
    return f"[नेपाली] {ne_text}  |  [हिन्दी] {hi_text}"


def toss_intro_commentary(
    team_a: str,
    cap_a: str,
    team_b: str,
    cap_b: str,
    stadium: str,
    pitch_label: str,
    weather_label: str,
) -> dict[str, str]:
    ne = (
        f"नमस्ते! {stadium} बाट NPL २०२६ को प्रत्यक्ष टस! {team_a} का कप्तान {cap_a} र "
        f"{team_b} का कप्तान {cap_b} पिचमा तयार छन् — {pitch_label} सतह र {weather_label} मौसम।"
    )
    hi = (
        f"नमस्कार! {stadium} से NPL 2026 का लाइव टॉस! {team_a} के कप्तान {cap_a} और "
        f"{team_b} के कप्तान {cap_b} पिच पर मौजूद हैं — {pitch_label} पिच और {weather_label} मौसम।"
    )
    en = (
        f"Welcome to {stadium} for the NPL 2026 Pitchside Toss! Captains {cap_a} ({team_a}) "
        f"and {cap_b} ({team_b}) are ready on a {pitch_label} deck under {weather_label} conditions."
    )
    return {
        "commentary_ne": ne,
        "commentary_hi": hi,
        "commentary_en": en,
        "commentary": format_dual(ne, hi),
    }


def toss_coin_landed_commentary(
    coin: str,
    winner: str,
    winner_cap: str,
    player_won: bool,
    advice_en: str,
) -> dict[str, str]:
    coin_label = "हेड्स" if coin == "heads" else "टेल्स"
    if player_won:
        ne = (
            f"सिक्का {coin_label} मा खस्यो! {winner} का कप्तान {winner_cap} ले टस जितेका छन् — "
            f"अब पहिले ब्याटिङ रोज्ने कि बलिङ?"
        )
        hi = (
            f"सिक्का {coin_label} पर गिरा! {winner} के कप्तान {winner_cap} ने टॉस जीत लिया है — "
            f"अब पहले बल्लेबाजी चुनेंगे या गेंदबाजी?"
        )
        en = f"It's {coin.upper()}! {winner} captain {winner_cap} wins the toss! Bat or Bowl first? {advice_en}"
    else:
        ne = f"सिक्का {coin_label} मा खस्यो! {winner} का कप्तान {winner_cap} ले टस जितेका छन्।"
        hi = f"सिक्का {coin_label} पर गिरा! {winner} के कप्तान {winner_cap} ने टॉस जीता है।"
        en = f"It's {coin.upper()}! {winner} captain {winner_cap} wins the toss!"
    return {
        "commentary_ne": ne,
        "commentary_hi": hi,
        "commentary_en": en,
        "commentary": format_dual(ne, hi),
    }


def toss_commentary(
    coin: str,
    winner: str,
    decision: str,
    advice_en: str,
    *,
    winner_cap: str = "",
    loser: str = "",
    loser_cap: str = "",
) -> dict[str, str]:
    coin_label = "हेड्स" if coin == "heads" else "टेल्स"
    dec_hi = "पहले बल्लेबाजी" if decision == "bat" else "पहले गेंदबाजी"
    dec_ne = "पहिले ब्याटिङ" if decision == "bat" else "पहिले बलिङ"
    cap_tag = f" ({winner_cap})" if winner_cap else ""

    ne = (
        f"टस अपडेट: सिक्का {coin_label} मा खस्यो! {winner}{cap_tag} ले टस जितेर "
        f"{dec_ne} गर्ने घोषणा गरेका छन्।"
    )
    hi = (
        f"टॉस अपडेट: सिक्का {coin_label} गिरा! {winner}{cap_tag} ने टॉस जीतकर "
        f"{dec_hi} का फैसला किया है।"
    )
    en = f"Coin landed {coin.upper()}! {winner}{cap_tag} won the toss and elected to {decision.upper()}. {advice_en}"

    if decision == "bat":
        w_quote = '"The surface looks firm — we want to put big runs on the board early!"'
        l_quote = '"We don\'t mind bowling first; our pacers will look for early breakthroughs."'
    else:
        w_quote = '"We\'ll bowl first, read the conditions, and chase it down cleanly."'
        l_quote = '"We actually wanted to bat first anyway — excited to set a strong target!"'

    return {
        "commentary_ne": ne,
        "commentary_hi": hi,
        "commentary_en": en,
        "commentary": format_dual(ne, hi),
        "winner_quote": w_quote,
        "loser_quote": l_quote,
    }


def innings_start_commentary(
    team: str, target: int, overs: int
) -> dict[str, str]:
    ne = f"दोस्रो इनिङ्स सुरु! {team} लाई जितका लागि {overs} ओभरमा {target} रन आवश्यक छ।"
    hi = f"दूसरी पारी शुरू! {team} को जीत के लिए {overs} ओवर में {target} रनों का लक्ष्य मिला है।"
    en = f"Innings 2 begins! {team} chase {target} runs in {overs} overs."
    return {
        "commentary_ne": ne,
        "commentary_hi": hi,
        "commentary_en": en,
        "commentary": format_dual(ne, hi),
    }


def wide_commentary(bowler: str) -> dict[str, str]:
    ne = f"वाइड बल! {bowler} ले लाइन बाहिर फाले — १ अतिरिक्त रन।"
    hi = f"वाइड बॉल! {bowler} की गेंद लाइन से बाहर — 1 अतिरिक्त रन।"
    en = f"Wide! {bowler} drifts past the tramline — +1 extra."
    return {
        "commentary_ne": ne,
        "commentary_hi": hi,
        "commentary_en": en,
        "commentary": format_dual(ne, hi),
    }


def ball_commentary(
    rng: random.Random,
    *,
    batter: str,
    bowler: str,
    shot_id: int,
    shot_name: str,
    delivery_id: int,
    delivery_name: str,
    runs: int,
    loft: bool,
    is_wicket: bool,
    dismissal_type: str,
    dismissal_text: str,
    is_no_ball: bool,
) -> dict[str, str]:
    s_hi = SHOT_HI.get(shot_id, shot_name)
    s_ne = SHOT_NE.get(shot_id, shot_name)
    d_hi = DELIVERY_HI.get(delivery_id, delivery_name)
    d_ne = DELIVERY_NE.get(delivery_id, delivery_name)

    if is_wicket:
        if dismissal_type == "bowled":
            ne = rng.choice([
                f"गिल्ली उड्यो! {bowler} को {d_ne} मा {batter} क्लिन बोल्ड! दर्शकमा उत्साह!",
                f"सिधै स्टम्पमा! {bowler} ले {batter} को अफ स्टम्प उडाइदिए!",
            ])
            hi = rng.choice([
                f"रवि शास्त्री: स्टंप्स बिखर गए! {bowler} की {d_hi} पर {batter} क्लीन बोल्ड — गजब की गेंद!",
                f"हर्षा भोगले: सीधा डंडों पर और काम तमाम! {bowler} ने {batter} को शानदार अंदाज में बोल्ड किया!",
            ])
            en = f"TIMBER! {bowler} shatters the stumps! {batter} {dismissal_text}."
        elif dismissal_type == "caught":
            ne = rng.choice([
                f"आउट! हावामा उठेको बल सुरक्षित क्याच! {batter} पेभिलियन फर्किए!",
                f"क्याच आउट! {bowler} को चलाखीपूर्ण बलमा {batter} ले ठूलो सट खेल्दा फसे!",
            ])
            hi = rng.choice([
                f"रवि शास्त्री: हवा में ऊंची गेंद और लाजवाब कैच! {batter} को पवेलियन लौटना होगा!",
                f"हर्षा भोगले: कमाल की चालाकी! {bowler} के जाल में फंसे {batter}, बड़ा विकेट!",
            ])
            en = f"OUT! Caught cleanly in the field! {batter} {dismissal_text}."
        elif dismissal_type == "lbw":
            ne = f"एलबीडब्लू आउट! {bowler} को बल प्याडमा लाग्यो र अम्पायरको औंला उठ्यो!"
            hi = f"हर्षा भोगले: बिल्कुल स्टंप्स के सामने! {bowler} की सीधी गेंद पैड से टकराई, अंपायर की उंगली खड़ी — एलबीडब्ल्यू आउट!"
            en = f"PLUMB! Umpire raises the finger — {batter} {dismissal_text}."
        elif dismissal_type == "stumped":
            ne = f"स्टम्प्ड! {bowler} को घुमाउमा {batter} बिट भए, किपरले तुरुन्तै बेल्स झारे!"
            hi = f"रवि शास्त्री: बिजली जैसी तेजी! {bowler} की फिरकी से चकमा खाए {batter} और विकेटकीपर ने गिल्लियां बिखेर दीं!"
            en = f"STUMPED! Beaten by sharp turn! {batter} {dismissal_text}."
        else:
            ne = f"डाइरेक्ट हिट! द्रुत सिंगल लिने प्रयासमा {batter} रन आउट!"
            hi = f"हर्षा भोगले: डायरेक्ट थ्रो! तेज सिंगल चुराने के जोखिम में {batter} रन आउट!"
            en = f"DIRECT HIT! {batter} run out trying a risky single!"
    elif runs == 6:
        ne = rng.choice([
            f"गगनचुम्बी छक्का! {batter} को ब्याटबाट {s_ne}, बल सिधै दर्शकदीर्घामा! ६ रन!",
            f"आतिशबाजी! {batter} ले {bowler} को बललाई मैदान बाहिर पठाए — शानदार छक्का!",
        ])
        hi = rng.choice([
            f"रवि शास्त्री: गेंद गोली की तरह सीधे दर्शकों के बीच! {batter} का {s_hi} — धमाकेदार 6 रन!",
            f"हर्षा भोगले: क्या टाइमिंग और क्या क्लास! {batter} ने {bowler} की गेंद को बाउंड्री के पार भेज दिया — 6 रन!",
        ])
        en = f"MASSIVE SIX! {batter} launches a {'lofted ' if loft else ''}{shot_name} into the stands!"
    elif runs == 4:
        ne = rng.choice([
            f"चौका! {batter} को दमदार {s_ne}, फिल्डर हेर्दै रहे — ४ रन!",
            f"उत्कृष्ट टाइमिङ! ग्याप चिर्दै बल बाउन्ड्री रोप पार, {batter} का नाममा ४ रन!",
        ])
        hi = rng.choice([
            f"रवि शास्त्री: गोली की रफ्तार से सीमा रेखा पार! {batter} का करारा {s_hi} — 4 रन!",
            f"हर्षा भोगले: फील्डर सिर्फ दर्शक बनकर रह गए! {batter} ने खूबसूरती से जड़ा 4 रन!",
        ])
        en = f"CRACKING FOUR! {batter} threads the {shot_name} through the gap!"
    elif runs == 0:
        if shot_id == 6 and not loft:
            ne = f"ठोस बचाउ! {batter} ले {bowler} को {d_ne} लाई सम्मानपूर्वक रोके।"
            hi = f"हर्षा भोगले: सधा हुआ बचाव! {batter} ने {bowler} की {d_hi} को पूरे सम्मान के साथ रोका।"
            en = f"Solid dead-bat defense from {batter}."
        else:
            ne = f"डट बल! {bowler} को कसिलो {d_ne}, {batter} ले रन निकाल्न सकेनन्।"
            hi = f"रवि शास्त्री: शानदार डॉट बॉल! {bowler} की कसी हुई {d_hi}, {batter} पर दबाव बढ़ता हुआ!"
            en = f"Dot ball! Tight {delivery_name} from {bowler}."
    else:
        ne = f"{batter} ले {s_ne} मार्फत दौडेर {runs} रन जोडे।"
        hi = rng.choice([
            f"हर्षा भोगले: समझदारी भरा क्रिकेट! {batter} ने {s_hi} खेलकर तेजी से {runs} {'रन पूरा किया' if runs == 1 else 'रन बटोरे'}।",
            f"रवि शास्त्री: बढ़िया रनिंग बिटवीन द विकेट्स! {batter} के खाते में {runs} {'रन' if runs == 1 else 'रन'}।",
        ])
        en = f"{batter} works the {shot_name} for {runs} {'run' if runs == 1 else 'runs'}."

    if is_no_ball:
        ne = f"नो बल! अर्को बल फ्रि-हिट! {ne}"
        hi = f"नो बॉल! अगली गेंद फ्री-हिट! {hi}"
        en = f"NO BALL! Free Hit next ball! {en}"

    return {
        "commentary_ne": ne,
        "commentary_hi": hi,
        "commentary_en": en,
        "commentary": format_dual(ne, hi),
    }


def drs_commentary(
    verdict: str,
    batter: str,
    reviews_left: int,
    *,
    side: str = "batting",
    bowler: str = "",
) -> dict[str, str]:
    if side == "bowling":
        if verdict == "OVERTURNED":
            ne = f"डिआरएस उल्टियो! तीनै रातो — {batter} आउट! {bowler} लाई महत्वपूर्ण विकेट, रिभ्यु सुरक्षित!"
            hi = f"डीआरएस पलटा! तीनों रेड — {batter} आउट! {bowler} को बड़ा विकेट मिला, रिव्यू बरकरार!"
            en = f"DRS OVERTURNED! Three reds — {batter} is OUT! Big breakthrough for {bowler}, review retained!"
        elif verdict == "UMPIRES_CALL":
            ne = f"अम्पायर्स कल! {batter} नट आउट नै रहे, बलिङ टिमको रिभ्यु सुरक्षित छ।"
            hi = f"अंपायर्स कॉल! {batter} नॉट आउट ही रहेंगे, गेंदबाजी टीम का रिव्यू बचा रहा।"
            en = f"DRS: UMPIRE'S CALL! {batter} stays NOT OUT, bowling review retained."
        else:
            ne = f"डिआरएस खारेज! {batter} नट आउट! बलिङ टिमको रिभ्यु गुम्यो — बाँकी रिभ्यु: {reviews_left}।"
            hi = f"डीआरएस खारिज! {batter} नॉट आउट! गेंदबाजी टीम ने रिव्यू गंवाया — शेष रिव्यू: {reviews_left}।"
            en = f"DRS UPHELD! {batter} survives NOT OUT! {reviews_left} bowling review(s) left."
    else:
        if verdict == "OVERTURNED":
            ne = f"डिआरएस उल्टियो! {batter} नट आउट! थर्ड अम्पायरले निर्णय बदले, रिभ्यु सुरक्षित!"
            hi = f"डीआरएस पलटा! {batter} नॉट आउट! थर्ड अंपायर ने फैसला बदला, रिव्यू बरकरार!"
            en = f"DRS OVERTURNED! {batter} survives — decision changed to NOT OUT! Review retained."
        elif verdict == "UMPIRES_CALL":
            ne = "अम्पायर्स कल! मूल आउट निर्णय कायम रह्यो, तर रिभ्यु बचेको छ।"
            hi = "अंपायर्स कॉल! मैदानी अंपायर का आउट फैसला बरकरार, रिव्यू सुरक्षित रहा।"
            en = "DRS: UMPIRE'S CALL! Original OUT stands, review retained."
        else:
            ne = f"डिआरएस खारेज! तीनै रातो — आउट कायम! बाँकी रिभ्यु: {reviews_left}।"
            hi = f"डीआरएस खारिज! तीनों रेड — आउट करार! शेष रिव्यू: {reviews_left}।"
            en = f"DRS UPHELD! Three reds — OUT stands! {reviews_left} review(s) left."
    return {
        "commentary_ne": ne,
        "commentary_hi": hi,
        "commentary_en": en,
        "commentary": format_dual(ne, hi),
    }


def half_century_commentary(
    batter: str, balls: int = 0, fours: int = 0, sixes: int = 0
) -> dict[str, str]:
    """Authentic Hindi, Nepali, and English commentary for a 50-run Half-Century."""
    hi = (
        f"शानदार अर्धशतक! {batter} ने {balls} गेंदों में शानदार 50 रन पूरे किए — "
        f"{fours} चौके और {sixes} छक्के! बल्ला और हेलमेट उठाकर दर्शकों का अभिवादन, पूरे स्टेडियम में जबरदस्त तालियां!"
    )
    ne = (
        f"भव्य अर्धशतक! {batter} ले {balls} बलमा शानदार ५० रन पूरा गरे — "
        f"{fours} चौका र {sixes} छक्का! ब्याट र हेलमेट उठाउँदै दर्शकलाई अभिवादन, स्टेडियमभरि तालीको गडगडाहट!"
    )
    en = (
        f"MAGNIFICENT HALF-CENTURY! {batter} reaches 50 off {balls} balls ({fours} fours, {sixes} sixes)! "
        f"Raises the bat and helmet to a roaring standing ovation!"
    )
    return {
        "commentary_ne": ne,
        "commentary_hi": hi,
        "commentary_en": en,
        "commentary": format_dual(ne, hi),
    }


def motm_ceremony_commentary(
    player_name: str, team: str, summary: str
) -> dict[str, str]:
    """Authentic Hindi, Nepali, and English commentary for Man of the Match presentation."""
    hi = (
        f"मैन ऑफ द मैच पुरस्कार समारोह! आज के मुकाबले के असली हीरो {team} के {player_name} ({summary}) "
        f"ने शानदार प्रदर्शन कर ट्रॉफी अपने नाम की! साथियों और दर्शकों की जोरदार तालियां!"
    )
    ne = (
        f"म्यान अफ द म्याच पुरस्कार समारोह! आजको खेलका नायक {team} का {player_name} ({summary}) "
        f"ले उत्कृष्ट प्रदर्शन गर्दै ट्रफी उचालेका छन्! साथी खेलाडी र दर्शकको भव्य ताली!"
    )
    en = (
        f"MAN OF THE MATCH CEREMONY! {player_name} of {team} ({summary}) receives the match trophy "
        f"to thunderous applause from teammates and fans!"
    )
    return {
        "commentary_ne": ne,
        "commentary_hi": hi,
        "commentary_en": en,
        "commentary": format_dual(ne, hi),
    }


def championship_celebration_commentary(
    winner: str,
    runner_up: str = "",
    captain: str = "",
    tournament_name: str = "नेपाल प्रीमियर लीग (NPL) 2026",
) -> dict[str, str]:
    """Grand championship celebration commentary in Hindi, Nepali, and English."""
    cap_txt = f"कप्तान {captain} ने " if captain else ""
    hi = (
        f"बधाई हो चैंपियंस! {winner} ने जीत लिया है {tournament_name} का खिताब! "
        f"{cap_txt}टीम के साथ सुनहरी ट्रॉफी हवा में उठाई — स्टेडियम में आतिशबाजी, कंफेटी और जीत का महा-जश्न! "
        f"उपविजेता {runner_up} को भी शानदार खेल के लिए रजत पदक!"
    )
    ne = (
        f"बधाई छ च्याम्पियन्स! {winner} ले जितेको छ {tournament_name} को ऐतिहासिक उपाधि! "
        f"टिमसँगै सुनौलो ट्रफी उचालिएको छ — आतिशबाजी, कन्फेटी र स्टेडियमभरि भव्य उत्सव! "
        f"उपविजेता {runner_up} लाई पनि उत्कृष्ट खेलका लागि सम्मान!"
    )
    en = (
        f"CHAMPIONS! {winner} lift the {tournament_name} Championship Trophy! "
        f"Fireworks, golden confetti, medals, and ecstatic celebrations light up the stadium! "
        f"Commiserations and silver medals to runners-up {runner_up}."
    )
    return {
        "commentary_ne": ne,
        "commentary_hi": hi,
        "commentary_en": en,
        "commentary": format_dual(ne, hi),
    }


def partnership_milestone_commentary(
    milestone: int,
    batter_a: str,
    batter_b: str,
    runs: int,
    balls: int,
) -> dict[str, str]:
    """Authentic Hindi, Nepali, and English commentary for 50, 100, 150+ partnerships."""
    hi = (
        f"शानदार {milestone} रन की साझेदारी! {batter_a} और {batter_b} ने मिलकर "
        f"{balls} गेंदों में {runs} रन जोड़े! दोनों बल्लेबाजों के बीच जबरदस्त तालमेल, स्टेडियम में जोरदार तालियां!"
    )
    ne = (
        f"भव्य {milestone} रनको साझेदारी! {batter_a} र {batter_b} ले मिलेर "
        f"{balls} बलमा {runs} रन जोडे! उत्कृष्ट तालमेल र स्टेडियमभरि तालीको गडगडाहट!"
    )
    en = (
        f"{milestone}-RUN PARTNERSHIP! {batter_a} and {batter_b} bring up {runs} off {balls} balls together!"
    )
    return {
        "commentary_ne": ne,
        "commentary_hi": hi,
        "commentary_en": en,
        "commentary": format_dual(ne, hi),
    }


def century_commentary(
    batter: str, balls: int = 0, fours: int = 0, sixes: int = 0
) -> dict[str, str]:
    """Authentic Hindi, Nepali, and English commentary for a 100-run Century."""
    hi = (
        f"ऐतिहासिक शतक! {batter} ने सिर्फ {balls} गेंदों में शानदार 100 रन पूरे किए — "
        f"{fours} चौके और {sixes} छक्के! बल्ला और हेलमेट हवा में, पूरा स्टेडियम खड़ा होकर सलाम कर रहा है!"
    )
    ne = (
        f"ऐतिहासिक शतक! {batter} ले {balls} बलमा भव्य १०० रन पूरा गरे — "
        f"{fours} चौका र {sixes} छक्का! ब्याट र हेलमेट उठाउँदै अभिवादन, स्टेडियमभरि स्टैंडिङ ओभेसन!"
    )
    en = (
        f"HUNDRED! A MAGNIFICENT CENTURY! {batter} raises the bat and helmet after reaching 100 off {balls} balls "
        f"({fours} fours, {sixes} sixes) to a standing ovation!"
    )
    return {
        "commentary_ne": ne,
        "commentary_hi": hi,
        "commentary_en": en,
        "commentary": format_dual(ne, hi),
    }


def hat_trick_commentary(bowler: str, batter: str, streak: int = 3) -> dict[str, str]:
    """Authentic Hindi, Nepali, and English commentary for a Hat-Trick (3+ consecutive wickets)."""
    tag_en = "HAT-TRICK!" if streak == 3 else f"{streak} IN {streak}!"
    tag_hi = "हैट-ट्रिक!" if streak == 3 else f"लगातार {streak} गेंदों पर {streak} विकेट!"
    tag_ne = "ह्याट्रिक!" if streak == 3 else f"लगातार {streak} बलमा {streak} विकेट!"
    hi = (
        f"{tag_hi} अविश्वसनीय गेंदबाजी! {bowler} ने {batter} को आउट कर ऐतिहासिक कारनामा कर दिखाया — "
        f"पूरा स्टेडियम झूम उठा है!"
    )
    ne = (
        f"{tag_ne} ऐतिहासिक बलिङ! {bowler} ले {batter} लाई आउट गर्दै शानदार ह्याट्रिक पूरा गरे — "
        f"स्टेडियमभरि उत्साह!"
    )
    en = f"{tag_en} SENSATIONAL! {bowler} dismisses {batter} to complete {streak} wickets in {streak} consecutive legal balls!"
    return {
        "commentary_ne": ne,
        "commentary_hi": hi,
        "commentary_en": en,
        "commentary": format_dual(ne, hi),
    }
