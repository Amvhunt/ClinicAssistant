"""Multilingual support for CarePlus Clinic Assistant.

Supported languages: English (en), Yoruba (yo), Hausa (ha), Igbo (ig),
Pidgin English (pcm), French (fr), Portuguese (pt).
"""

TRANSLATIONS: dict[str, dict[str, str]] = {
    "welcome": {
        "en": (
            "👋 Welcome to CarePlus Clinic! I'm your Clinic Assistant. "
            "I can help you with symptom assessment, booking or rescheduling appointments, "
            "checking doctor availability, or answering questions about our services.\n\n"
            "What would you like to do today?"
        ),
        "yo": (
            "👋 Ẹ kú àbọ̀ sí CarePlus Clinic! Mo jẹ́ Olùrànlọ́wọ́ Ilé-ìwòsàn yín. "
            "Mo lè ràn yín lọ́wọ́ pẹ̀lú àyẹ̀wò àmì àìsàn, ṣíṣe tàbí yíyí ìpàdé padà, "
            "wíwo àkókò dókítà, tàbí dáhùn àwọn ìbéèrè nípa àwọn iṣẹ́ wa.\n\n"
            "Kí ni ẹ fẹ́ ṣe lónìí?"
        ),
        "ha": (
            "👋 Barka da zuwa CarePlus Clinic! Ni ne Mai Taimakon Asibiti. "
            "Zan iya taimaka muku da tantance alamun rashin lafiya, yin ko canja alƙawari, "
            "duba lokacin likita, ko amsa tambayoyi game da ayyukanmu.\n\n"
            "Me kuke so ku yi yau?"
        ),
        "ig": (
            "👋 Nnọọ na CarePlus Clinic! Abụ m Onye Enyemaka Ụlọ Ọgwụ gị. "
            "M nwere ike inyere gị aka na nyocha mgbaàmà ọrịa, ịhọpụta ma ọ bụ gbanwee nzute, "
            "ilele oge dọkịta, ma ọ bụ ịza ajụjụ gbasara ọrụ anyị.\n\n"
            "Kedu ihe ị chọrọ ime taa?"
        ),
        "pcm": (
            "👋 Welcome to CarePlus Clinic! I be your Clinic Assistant. "
            "I fit help you check your symptoms, book or reschedule appointment, "
            "check doctor availability, or answer any question about our services.\n\n"
            "Wetin you wan do today?"
        ),
        "fr": (
            "👋 Bienvenue à la Clinique CarePlus ! Je suis votre Assistant de Clinique. "
            "Je peux vous aider avec l'évaluation des symptômes, la prise ou la reprogrammation "
            "de rendez-vous, la vérification de la disponibilité des médecins, ou répondre à vos questions.\n\n"
            "Que souhaitez-vous faire aujourd'hui ?"
        ),
        "pt": (
            "👋 Bem-vindo à Clínica CarePlus! Sou o seu Assistente de Clínica. "
            "Posso ajudá-lo com avaliação de sintomas, agendamento ou reagendamento de consultas, "
            "verificação de disponibilidade médica, ou responder perguntas sobre nossos serviços.\n\n"
            "O que gostaria de fazer hoje?"
        ),
    },
    "book_appointment": {
        "en": "📋 Book Appointment",
        "yo": "📋 Ṣe Ìpàdé",
        "ha": "📋 Yi Alƙawari",
        "ig": "📋 Hụpụta Nzute",
        "pcm": "📋 Book Appointment",
        "fr": "📋 Prendre rendez-vous",
        "pt": "📋 Marcar consulta",
    },
    "check_symptoms": {
        "en": "🩺 Check Symptoms",
        "yo": "🩺 Ṣàyẹ̀wò Àmì Àìsàn",
        "ha": "🩺 Duba Alamun Rashin Lafiya",
        "ig": "🩺 Nyochaa Mgbaàmà",
        "pcm": "🩺 Check Symptoms",
        "fr": "🩺 Vérifier les symptômes",
        "pt": "🩺 Verificar sintomas",
    },
    "reschedule": {
        "en": "🔄 Reschedule / Cancel",
        "yo": "🔄 Yí Padà / Fagilé",
        "ha": "🔄 Canja / Soke",
        "ig": "🔄 Gbanwee / Kagbuo",
        "pcm": "🔄 Reschedule / Cancel",
        "fr": "🔄 Reprogrammer / Annuler",
        "pt": "🔄 Reagendar / Cancelar",
    },
    "enquiry": {
        "en": "❓ Enquiry",
        "yo": "❓ Ìbéèrè",
        "ha": "❓ Tambaya",
        "ig": "❓ Ajụjụ",
        "pcm": "❓ Ask Question",
        "fr": "❓ Renseignement",
        "pt": "❓ Consulta",
    },
    "choose_speciality": {
        "en": "Please choose a medical speciality:",
        "yo": "Jọ̀wọ́ yan irú àìsàn tí ẹ fẹ́:",
        "ha": "Don Allah zaɓi irin aikin likita:",
        "ig": "Biko họrọ ụdị ọrụ dọkịta:",
        "pcm": "Abeg pick the type of doctor wey you want:",
        "fr": "Veuillez choisir une spécialité médicale :",
        "pt": "Por favor, escolha uma especialidade médica:",
    },
    "choose_date": {
        "en": "When would you like to visit?",
        "yo": "Ìgbà wo ni ẹ fẹ́ wá?",
        "ha": "Yaushe kuke so ku zo?",
        "ig": "Kedu mgbe ị chọrọ ịbịa?",
        "pcm": "When you wan come?",
        "fr": "Quand souhaitez-vous venir ?",
        "pt": "Quando gostaria de vir?",
    },
    "choose_slot": {
        "en": "Pick an available time slot:",
        "yo": "Yan àkókò tí ó wà:",
        "ha": "Zaɓi lokacin da yake samuwa:",
        "ig": "Họrọ oge dị:",
        "pcm": "Pick the time wey dey available:",
        "fr": "Choisissez un créneau horaire disponible :",
        "pt": "Escolha um horário disponível:",
    },
    "confirm_prompt": {
        "en": "Confirm or Cancel?",
        "yo": "Jẹ́rìí tàbí fagilé?",
        "ha": "Tabbatar ko soke?",
        "ig": "Kwado ka kagbuo?",
        "pcm": "You wan confirm or cancel?",
        "fr": "Confirmer ou annuler ?",
        "pt": "Confirmar ou cancelar?",
    },
    "enter_name": {
        "en": "Please enter your full name:",
        "yo": "Jọ̀wọ́ kọ orúkọ rẹ ní kíkún:",
        "ha": "Don Allah shigar da sunan ku cikakke:",
        "ig": "Biko tinye aha gị zuru ezu:",
        "pcm": "Abeg enter your full name:",
        "fr": "Veuillez entrer votre nom complet :",
        "pt": "Por favor, insira seu nome completo:",
    },
    "enter_phone": {
        "en": "Please enter your phone number:",
        "yo": "Jọ̀wọ́ kọ nọ́mbà fóònù rẹ:",
        "ha": "Don Allah shigar da lambar wayar ku:",
        "ig": "Biko tinye nọmba ekwentị gị:",
        "pcm": "Abeg enter your phone number:",
        "fr": "Veuillez entrer votre numéro de téléphone :",
        "pt": "Por favor, insira seu número de telefone:",
    },
    "enter_email": {
        "en": "Please enter your email address (or type 'skip'):",
        "yo": "Jọ̀wọ́ kọ àdírẹ́ẹ̀sì ímeèlù rẹ (tàbí tẹ 'skip'):",
        "ha": "Don Allah shigar da adireshin imel ku (ko rubuta 'skip'):",
        "ig": "Biko tinye adreesị email gị (ma ọ bụ pịnye 'skip'):",
        "pcm": "Abeg enter your email (or type 'skip'):",
        "fr": "Veuillez entrer votre adresse e-mail (ou tapez 'skip') :",
        "pt": "Por favor, insira seu e-mail (ou digite 'skip'):",
    },
    "booking_confirmed": {
        "en": "✅ Appointment Confirmed!",
        "yo": "✅ Ìpàdé ti jẹ́rìí!",
        "ha": "✅ An tabbatar da alƙawari!",
        "ig": "✅ Emekwara nzute!",
        "pcm": "✅ Appointment don confirm!",
        "fr": "✅ Rendez-vous confirmé !",
        "pt": "✅ Consulta confirmada!",
    },
    "cancelled": {
        "en": "Booking cancelled. Send 'hi' to start again.",
        "yo": "Ìpàdé ti fagilé. Fi 'hi' ránṣẹ́ láti bẹ̀rẹ̀ lẹ́ẹ̀kan sí i.",
        "ha": "An soke alƙawari. Aika 'hi' don sake farawa.",
        "ig": "Akagbuola nzute. Ziga 'hi' iji malite ọzọ.",
        "pcm": "Booking don cancel. Send 'hi' to start again.",
        "fr": "Réservation annulée. Envoyez 'hi' pour recommencer.",
        "pt": "Agendamento cancelado. Envie 'hi' para recomeçar.",
    },
    "today": {
        "en": "Today",
        "yo": "Lónìí",
        "ha": "Yau",
        "ig": "Taa",
        "pcm": "Today",
        "fr": "Aujourd'hui",
        "pt": "Hoje",
    },
    "tomorrow": {
        "en": "Tomorrow",
        "yo": "Ọ̀la",
        "ha": "Gobe",
        "ig": "Echi",
        "pcm": "Tomorrow",
        "fr": "Demain",
        "pt": "Amanhã",
    },
    "confirm": {
        "en": "Confirm",
        "yo": "Jẹ́rìí",
        "ha": "Tabbatar",
        "ig": "Kwado",
        "pcm": "Confirm",
        "fr": "Confirmer",
        "pt": "Confirmar",
    },
    "cancel": {
        "en": "Cancel",
        "yo": "Fagilé",
        "ha": "Soke",
        "ig": "Kagbuo",
        "pcm": "Cancel",
        "fr": "Annuler",
        "pt": "Cancelar",
    },
    "change_slot": {
        "en": "Change Slot",
        "yo": "Yí Àkókò Padà",
        "ha": "Canja Lokaci",
        "ig": "Gbanwee Oge",
        "pcm": "Change Time",
        "fr": "Changer l'heure",
        "pt": "Mudar horário",
    },
}

SUPPORTED_LANGUAGES = {
    "en": "English",
    "yo": "Yoruba",
    "ha": "Hausa",
    "ig": "Igbo",
    "pcm": "Pidgin English",
    "fr": "French",
    "pt": "Portuguese",
}


def t(key: str, lang: str = "en") -> str:
    """Translate a key into the requested language, falling back to English."""
    entry = TRANSLATIONS.get(key, {})
    return entry.get(lang, entry.get("en", key))


def get_supported_languages() -> dict[str, str]:
    return SUPPORTED_LANGUAGES
