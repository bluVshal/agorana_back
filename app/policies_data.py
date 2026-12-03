"""The fictional company's rules, in English and French. Written for this demo; not legal advice."""

POLICIES = [
    ("annual-leave", {
        "en": ("Annual leave", [
            ("How many days", "Full-time staff get 22 working days of annual leave each calendar year. Weekends and company holidays are not counted."),
            ("Asking for leave", "Ask for annual leave in Agorana HR, at the latest the day before it starts. For more than 5 working days, please ask at least two weeks ahead. Your manager approves or refuses the request."),
            ("Carrying days over", "You may carry up to 5 unused days into the next year. Carried days must be used by the end of that year."),
            ("Changing your plans", "You can cancel a request that has not been decided, or approved leave that has not started yet."),
        ]),
        "fr": ("Congés annuels", [
            ("Nombre de jours", "Les employés à temps plein ont 22 jours ouvrés de congés annuels par année civile. Les week-ends et les jours fériés de l’entreprise ne sont pas comptés."),
            ("Demander un congé", "Demandez vos congés annuels dans Agorana HR, au plus tard la veille du départ. Pour plus de 5 jours ouvrés, merci de demander au moins deux semaines à l’avance. Votre responsable accepte ou refuse la demande."),
            ("Reporter des jours", "Vous pouvez reporter jusqu’à 5 jours non utilisés sur l’année suivante. Les jours reportés doivent être pris avant la fin de cette année-là."),
            ("Changer d’avis", "Vous pouvez annuler une demande en attente, ou un congé accepté qui n’a pas encore commencé."),
        ]),
    }),
    ("sick-leave", {
        "en": ("Sick leave", [
            ("How many days", "Full-time staff get 15 working days of sick leave each calendar year."),
            ("When you are ill", "Tell your manager before 09:30 on your first day away. Then record the leave in Agorana HR. You can record sick leave up to 14 days after it starts."),
            ("Medical certificate", "A medical certificate is needed when you are away for more than 2 working days in a row."),
            ("Privacy", "Colleagues see only that you are away. Your manager and HR can see the type of leave and your note."),
        ]),
        "fr": ("Congés maladie", [
            ("Nombre de jours", "Les employés à temps plein ont 15 jours ouvrés de congé maladie par année civile."),
            ("Quand vous êtes malade", "Prévenez votre responsable avant 9 h 30 le premier jour d’absence. Enregistrez ensuite le congé dans Agorana HR, au plus tard 14 jours après son début."),
            ("Certificat médical", "Un certificat médical est demandé pour une absence de plus de 2 jours ouvrés de suite."),
            ("Confidentialité", "Vos collègues voient seulement que vous êtes absent. Votre responsable et les RH voient le type de congé et votre note."),
        ]),
    }),
    ("remote-work", {
        "en": ("Working from home", [
            ("How often", "You may work from home up to 2 days a week, if your manager agrees. New staff work at the office for their first 3 months."),
            ("Hours", "Be available from 10:00 to 16:00, the same as at the office."),
            ("Equipment", "The company lends you a laptop and a headset. Furniture and internet at home are not paid for."),
        ]),
        "fr": ("Télétravail", [
            ("Fréquence", "Vous pouvez travailler de chez vous jusqu’à 2 jours par semaine, avec l’accord de votre responsable. Les nouveaux employés travaillent au bureau pendant leurs 3 premiers mois."),
            ("Horaires", "Soyez disponible de 10 h à 16 h, comme au bureau."),
            ("Matériel", "L’entreprise vous prête un ordinateur portable et un casque. Le mobilier et l’internet à la maison ne sont pas payés."),
        ]),
    }),
    ("travel", {
        "en": ("Travel and expenses", [
            ("Before you travel", "Ask your manager before booking any work trip."),
            ("What we pay", "We pay for transport, the hotel, and up to Rs 1,200 a day for meals."),
            ("Getting your money back", "Send your receipts to Finance within 30 days. You are paid back with your next salary."),
        ]),
        "fr": ("Déplacements et frais", [
            ("Avant de partir", "Demandez à votre responsable avant de réserver un déplacement professionnel."),
            ("Ce que nous payons", "Nous payons le transport, l’hôtel et jusqu’à 1 200 Rs par jour pour les repas."),
            ("Se faire rembourser", "Envoyez vos reçus aux Finances dans les 30 jours. Vous êtes remboursé avec votre prochain salaire."),
        ]),
    }),
    ("security", {
        "en": ("Computer security", [
            ("Passwords", "Use a different password for each account, and turn on two-step sign-in."),
            ("Lost devices", "Tell IT within 1 hour if you lose a laptop, phone or badge."),
            ("Customer information", "Never send customer information to a personal email address or copy it into a public AI tool."),
        ]),
        "fr": ("Sécurité informatique", [
            ("Mots de passe", "Utilisez un mot de passe différent pour chaque compte et activez la connexion en deux étapes."),
            ("Appareils perdus", "Prévenez l’informatique dans l’heure si vous perdez un ordinateur, un téléphone ou un badge."),
            ("Informations des clients", "N’envoyez jamais d’informations sur les clients à une adresse personnelle et ne les copiez pas dans un outil d’IA public."),
        ]),
    }),
    ("training", {
        "en": ("Training", [
            ("Budget", "Each person has Rs 25,000 a year for courses, books and exams. Unused money is not carried over."),
            ("Time", "You may use up to 4 working days a year for training. These do not come from your annual leave."),
            ("Asking", "Send your manager the course name, price and dates."),
        ]),
        "fr": ("Formation", [
            ("Budget", "Chaque personne a 25 000 Rs par an pour des cours, des livres et des examens. L’argent non utilisé n’est pas reporté."),
            ("Temps", "Vous pouvez utiliser jusqu’à 4 jours ouvrés par an pour vous former. Ils ne sont pas pris sur vos congés annuels."),
            ("Demander", "Envoyez à votre responsable le nom du cours, le prix et les dates."),
        ]),
    }),
]
