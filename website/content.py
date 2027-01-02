"""Website text in one place: edit here to change what the homepage and the technique pages say.

Each technique has its own page at /services/<slug>/. "db" is the printing method's name in the ERP
(Master data → Techniques) so the enquiry form can pre-select it.

PHOTOS live in static/website/img/photos/. They are free stock photos from Pexels for now (pexels.com/license:
free for commercial use, no credit needed). To use your own, save your photo over the file with the same name –
e.g. screen-printing.jpg, strip-1.jpg – any size or shape works, around 1400 px wide is plenty. Then change the
"photo_alt" / STRIP caption below if the picture shows something different.
Sources: screen-printing 27893067, table-printing 34117503, sublimation 6525848, heat-transfer 33650428,
dtf-printing 20042067, strip-1…10: 31112181, 27893026, 32641559, 31091544, 3966277, 31047132, 33650433, 31091541,
27893032, 32048365 (www.pexels.com/photo/<number>/).
"""

TECHNIQUES = [
    {
        "slug": "screen-printing", "photo": "website/img/photos/screen-printing.jpg", "photo_alt": "Automatic screen printing machines with a conveyor dryer", "photo_pos": "center 60%", "chips": ["20,000+ pcs a day", "14-colour machines"],
        "vis": "Animation: a design printed one colour at a time, each colour through its own screen.", "db": "Machine Screen Printing", "name": "Machine screen printing", "short": "Screen printing",
        "ask": "machine screen printing", "icon": "screens", "accent": "#2f8cff", "accent2": "#0d2f7a",
        "seo_title": "14-Colour Automatic Screen Printing in Karachi – Bulk Garment Printing",
        "seo_desc": "Bulk machine screen printing in Karachi: 20,000+ pieces a day on 5 American 14-colour automatic machines with M&R Sprint dryers. "
                    "Bright, durable multi-colour prints on T-shirts, hoodies and garments – screens made in-house, sample before bulk.",
        "tagline": "Export-quality bulk printing, at production speed.",
        "pitch_title": "Built for bulk. Finished to export quality.",
        "intro": "Big orders are where we shine – with capacity for 20,000+ pieces a day. Five American, high-quality 14-colour automatic screen printing machines and M&R "
                 "Sprint dryers deliver sharp, vibrant prints of up to 14 colours with every colour in register, at production speed – the thousandth piece "
                 "matches the first. Screens made in-house, a sample for your approval and quality checks on every lot mean "
                 "export-quality results and a fast turnaround, backed by 20+ years of experience.",
        "steps": [("Artwork & separations", "Our design team prepares your artwork and colour separations."),
                  ("Screens made in-house", "Your screens are made in-house – no waiting on outside suppliers."),
                  ("Sample for approval", "We print a sample on your fabric; bulk starts once you approve it."),
                  ("Automatic production", "Your order runs on our 14-colour automatic machines and M&R Sprint dryers, lot by lot."),
                  ("Checked & delivered", "Every lot is quality-checked, counted and delivered with a challan.")],
        "best_for": ["Bulk orders", "Logos, text and designs of up to 14 colours", "Brand and promotional garments", "One design across many sizes"],
        "works_on": ["Cotton", "Cotton-poly blends", "Fleece", "Light and dark garments"],
        "finish": "Bright, opaque colour that stands up to washing",
        "strengths": ["Capacity for 20,000+ pieces a day on five automatic machines",
                      "Every print fully cured on M&R Sprint dryers – made to last wash after wash",
                       "Up to 14 colours in one design, every colour in register",
                      "Strong, opaque colour, even on dark garments", "The same result from the first piece to the last",
                      "Best value per piece on large runs"],
        "good_to_know": ["Screens are a one-time setup per colour – the bigger the run, the better the value",
                         "Photo-style designs? We also print sublimation and DTF in-house"],
        "faq": [("How many pieces can you print a day?",
                 "Our screen printing capacity is 20,000+ pieces a day on five automatic machines – so large orders move fast."),
                ("How many colours can you screen print?",
                 "Up to 14 colours in a single design on our 14-colour automatic machines. Send your design and we'll confirm the colours on your quotation."),
                ("Why is there a screen charge?",
                 "Screens are made once for your design and used for the whole run. That's the one-time screen / setup charge on your quotation."),
                ("Can you screen print on dark garments?",
                 "Yes – screen printing gives strong, opaque colour on dark fabric.")],
        "facts": {"colours": "Up to 14 solid colours", "quantity": "Large runs – 20,000+ pcs a day", "fabrics": "Cotton, blends, fleece",
                  "dark": "Yes", "feel": "Slight ink layer", "setup": "Screen per colour"},
        # The machines – shown in the homepage section and as "Our machines" on the method's page
        "equipment": {
            "title": "Five 14-colour automatic screen printing machines",
            "text": "Five American, high-quality 14-colour automatic screen printing machines, paired with M&R Sprint conveyor dryers, "
                    "give us capacity for 20,000+ pieces a day – large orders run quickly and consistently – every colour printed in register and every print "
                    "properly cured, from the first piece to the last.",
            "stats": [("20,000+", "Pieces a day production capacity"), ("5", "Automatic screen printing machines"), ("M&R", "Sprint conveyor dryers"),
                      ("14", "Colours per design, printed in register")],
            "photos": [("website/img/machines/screen-1.jpg", "Automatic screen printing machines and a conveyor dryer"),
                       ("website/img/machines/screen-2.jpg", "Automatic press with stacks of printed garments"),
                       ("website/img/machines/screen-3.jpg", "14-colour automatic press from above")],
        },
        # Showcase carousel after the method – files in static/website/img/portfolio/<slug>/, (file, caption).
        # For now free Pexels stock photos (IDs 37043496, 37232797, 36942017, 37075908, 31700390, 1311588, 24602317,
        # 2451200); save photos of your own prints over them and change the title to e.g. "Our screen printing work".
        "portfolio_title": "SEE SOME OF OUR MACHINE SCREEN PRINTING WORK",
        "portfolio": [("01.jpg", "T-shirt · HD Print on black with halftone detail"),
                      ("02.jpg", "T-shirt · Vibrant multi-colour print on Brown"),
                      ("03.jpg", "Hoodie · Special PUFF GLITTER print on white"),
                      ("04.jpg", "T-shirt · Two colour print on white"),
                      ("05.jpg", "Hoodie · large back print"),
                      ("06.jpg", "T-shirt · Detailed Printing On Tote Bags"),
                      ("07.jpg", "Hoodie · Machine Screen Printing In Production"),
                      ("08.jpg", "T-shirt · Multicolor Printing On fabric"),
                      ("09.jpg", "T-shirt · multi-colour print on Mustard"),
                      ("10.jpg", "T-shirt · High-Density Print with Precision"),
                      ("11.jpg", "T-shirt · Vibrant Multi-Color Printing"),
                      ("12.jpg", "T-shirt · Textile Foil Printing On Fabric"),
                      ("13.jpg", "T-shirt · In House Design & Printing On Fabric"),
                      ("14.jpg", "T-shirt · Multi-Color Puff Print"),
                      ("15.jpg", "T-shirt · Multi-Color Printing"),
                      ("09.avif", "T-shirt · Thermal Gradient Printing On Fabric"),],
    },
    {
        "slug": "table-printing", "photo": "website/img/photos/table-printing.jpg", "photo_alt": "Printing on a long printing table", "photo_pos": "center 55%", "chips": ["5,000+ pcs a day", "No colour limit"],
        "vis": "Animation: a screen moving along the printing table, printing a repeat pattern on fabric.", "db": "Table Printing", "name": "Table printing", "short": "Table printing",
        "ask": "table printing", "icon": "table", "accent": "#9b7bff", "accent2": "#3b2a8c",
        "seo_title": "Table Printing in Karachi – Towels, Home Textiles & All-Over Prints",
        "seo_desc": "Table printing in Karachi on 5 long printing tables: 5,000+ pieces a day with no limit on colours. "
                    "Towels, home textiles, baby garments, hoodies and cut panels – sample first, 20+ years of experience.",
        "tagline": "Big, bold prints in any number of colours.",
        "pitch_title": "Big designs. Long lengths. Export quality.",
        "intro": "When your design is bigger than a garment, our five long printing tables take over – with capacity for "
                 "5,000+ pieces a day and no limit on the number of colours. Towels, home textiles, baby garments, hoodies "
                 "and cut panels are printed with an even, consistent repeat from one end of the run to the other. Screens made in-house, a sample for your approval and quality checks on every "
                 "lot mean export-quality results and a fast turnaround, backed by 20+ years of experience.",
        "steps": [("Artwork & repeat", "Our design team prepares your artwork, colour separations and repeat."),
                  ("Screens made in-house", "Your screens are made in-house – no waiting on outside suppliers."),
                  ("Sample for approval", "We print a sample on your fabric; bulk starts once you approve it."),
                  ("Table production", "Your towels, textiles or panels are printed on our five long printing tables, lot by lot."),
                  ("Checked & delivered", "Every lot is quality-checked, counted and delivered with a challan.")],
        "best_for": ["Towels and home textiles", "Baby garments", "Hoodies and cut panels", "All-over and oversized designs"],
        "works_on": ["Towels", "Home textiles", "Baby garments", "Hoodies", "Cut panels"],
        "finish": "Even coverage over large areas",
        "strengths": ["Capacity for 5,000+ pieces a day on five long printing tables",
                      "No limit on the number of colours in your design",
                      "All-over and oversized prints, bigger than any garment machine can take",
                      "An even, consistent repeat across long lengths",
                      "Export-quality finish, checked lot by lot"],
        "good_to_know": ["Screens are a one-time setup per colour – the bigger the run, the better the value",
                         "Photo-style designs? We also print sublimation and DTF in-house"],
        "faq": [("How many pieces can you print a day?",
                 "Our table printing capacity is 5,000+ pieces a day on five long printing tables."),
                ("How many colours can you print?",
                 "There's no limit on the number of colours. Send your design and we'll confirm everything on your quotation."),
                ("Can you print cut panels before stitching?",
                 "Yes – cut panels are printed on our tables and sent back ready for your stitching."),
                ("Can you print towels?",
                 "Yes – towels and home textiles are a big part of our table printing. Send the size, quantity and design for a quotation."),
                ("How big can the print be?",
                 "Table printing is made for large and all-over designs. Tell us the size you need and we'll confirm.")],
        "facts": {"colours": "No colour limit", "quantity": "Large runs – 5,000+ pcs a day", "fabrics": "Towels, home textiles, garments",
                  "dark": "Ask us", "feel": "Slight ink layer", "setup": "Screen per colour"},
        # "Our tables" – no photos yet: add ("website/img/machines/table-1.jpg", "caption") entries to "photos" to show a gallery.
        "equipment": {
            "eyebrow": "Our tables", "nav": "Tables", "title": "Five long printing tables",
            "text": "Five long printing tables give us capacity for 5,000+ pieces a day – towels, home textiles, baby "
                    "garments, hoodies and cut panels printed in any number of colours, with an even finish from the "
                    "first piece to the last.",
            "stats": [("5,000+", "Pieces a day production capacity"), ("5", "Long printing tables"),
                      ("No limit", "On the number of colours")],
            "photos": [],
        },
        # Showcase carousel – files in static/website/img/portfolio/table-printing/. Free Pexels stock for now
        # (IDs 31842962, 3890181, 12110930, 36557623, 6440479, 3769398, 29142028, 36296433, 8752796,
        # 18674213, 4794878, 30982102, 7525633, 4805484, 30982490) – swap in your own.
        "portfolio_title": "SEE SOME OF OUR TABLE PRINTING WORK",
        "portfolio": [("10.jpg", "Beach towels · large, bold designs"),
                      ("11.jpg", "Kitchen towels · striped designs"),
                      ("03.jpg", "Towels · printed designs"),
                      ("12.jpg", "Beach towel · large striped design"),
                      ("02.jpg", "Fabric · multi-colour floral all-over"),
                      ("13.jpg", "Kitchen towel · red check with motif"),
                      ("07.jpg", "Beach towel · full-size print"),
                      ("01.jpg", "Shirts · all-over tropical print"),
                      ("14.jpg", "Kitchen towels · packed sets"),
                      ("15.jpg", "Beach towels · striped range"),
                      ("04.jpg", "Fabric · bold geometric repeats"),
                      ("05.jpg", "Fabric · animal and polka-dot prints"),
                      ("06.jpg", "Fabric · white floral on navy"),
                      ("08.jpg", "Fabric · assorted prints"),
                      ("09.jpg", "Fabric · polka-dot repeat")],
    },
    {
        "slug": "heat-transfer", "photo": "website/img/photos/heat-transfer.jpg", "photo_alt": "Heat press with a printed T-shirt", "photo_pos": "35% 60%", "chips": ["ATMA machine", "Names & numbers"],
        "vis": "Animation: a heat press applying a name and number transfer to a dark shirt.", "db": "Heat Transfer", "name": "Machine heat transfer", "short": "Heat transfer",
        "ask": "heat transfer", "icon": "heat", "accent": "#ff8a3d", "accent2": "#8a3a06",
        "seo_title": "Machine Heat Transfer Printing in Karachi – Logos, Labels, Names & Numbers",
        "seo_desc": "Machine heat transfer printing in Karachi on our ATMA heat transfer screen printing machine: crisp logos, "
                    "labels, names and numbers on T-shirts, hoodies, jackets and sportswear – light or dark garments, sample before bulk.",
        "tagline": "Crisp logos, names and numbers – pressed to last.",
        "pitch_title": "Crisp detail. Clean edges. Export quality.",
        "intro": "When every detail has to be sharp, our heat transfer machines deliver. Transfers are screen printed in-house "
                 "on our ATMA heat transfer screen printing machine for the best results, then logos, labels, names and numbers are "
                 "pressed onto T-shirts, hoodies, jackets and sportswear with crisp edges and fine detail – on light and dark "
                 "garments alike. A sample for your approval and quality checks on every lot mean export-quality results "
                 "and a fast turnaround, backed by 20+ years of experience.",
        "steps": [("Artwork prepared", "Our design team prepares your logo, label or name-and-number list."),
                  ("Transfers printed", "Your transfers are screen printed on our ATMA machine, matched to your artwork and colours."),
                  ("Sample for approval", "We press a sample on your garment; production starts once you approve it."),
                  ("Machine pressing", "Every piece is pressed on our heat transfer machines, lot by lot."),
                  ("Checked & delivered", "Every lot is quality-checked, counted and delivered with a challan.")],
        "best_for": ["Logos and labels", "Names and numbers", "Sportswear and team kits", "Jackets and hard-to-print fabrics"],
        "works_on": ["Cotton, polyester and blends", "Dark and light garments", "Jackets and trousers"],
        "finish": "Crisp edges with a smooth, slightly raised feel",
        "strengths": ["Transfers screen printed in-house on our ATMA heat transfer machine",
                      "Crisp edges and fine detail, even on small logos", "A different name and number on every piece",
                      "Bright colour on light and dark garments", "Prints jackets and fabrics other methods find hard",
                      "Quick to set up – perfect as an add-on to any order"],
        "good_to_know": ["Big solid areas? Our screen printing gives a lighter feel on large designs",
                         "Photo-style, full-colour designs? We also print sublimation and DTF in-house"],
        "faq": [("Can you add a different name or number to each piece?",
                 "Yes – heat transfer suits personalised pieces. Send the list of names and numbers with your enquiry."),
                ("Can you print on jackets?",
                 "Yes, heat transfer works on many jacket fabrics. Tell us the jacket type and we'll confirm."),
                ("Is heat transfer good for small quantities?",
                 "Yes – it's quick to set up, so it suits short runs and add-ons.")],
        "facts": {"colours": "Fine detail, set colours", "quantity": "Short runs & add-ons", "fabrics": "Most fabrics",
                  "dark": "Yes", "feel": "Smooth, slightly raised", "setup": "Transfer per design"},
        # "Our machine" – no photos yet: add ("website/img/machines/heat-1.jpg", "caption") entries to "photos" to show a gallery.
        "equipment": {
            "eyebrow": "Our machine", "nav": "Machine", "title": "ATMA heat transfer screen printing",
            "text": "Our transfers are screen printed in-house on an ATMA heat transfer screen printing machine – for sharp "
                    "detail, clean edges and bright colour on every logo, label, name and number, then pressed to last.",
            "stats": [("ATMA", "Heat transfer screen printing machine"), ("In-house", "Transfers printed in our own factory"),
                      ("Light & dark", "Garments printed in crisp colour")],
            "photos": [],
        },
        # Showcase carousel – files in static/website/img/portfolio/heat-transfer/. Sample Pexels stock for now
        # (IDs 16678677, 37249209, 21820216, 5184688, 40489941) – swap in your own.
        "portfolio_title": "SEE SOME OF OUR HEAT TRANSFER WORK",
        "portfolio": [("01.jpg", "Hoodie · High density print with crisp edges"),
                      ("02.jpg", "Jogger · Special high density print with heat transfer"),
                      ("03.jpg", "jogger · chest logo"),
                      ("04.jpg", "Jacket · Highlight logo with heat transfer"),
                      ("05.png", "T-shirt · Multicolour print with heat transfer"),
                      ("06.jpg", "Hoodie · chest logo"),
                      ("07.jpg", "T-shirt · multi-colour print"),
                      ("08.jpg", "Sportswear · Shiny silicone print"),
                      ("09.jpg", "Jersey · Multicolour print"),
                      ("10.jpg", "Hoodie · chest special puff print"),],
    },
    {
        "slug": "sublimation", "photo": "website/img/photos/sublimation.jpg", "photo_alt": "Printed fabric running through a roll printing machine", "photo_pos": "center 45%", "chips": ["Unlimited colours", "No feel"],
        "vis": "Animation: a heat press transferring a full-colour photo print from paper into polyester.", "db": "Sublimation", "name": "Sublimation", "short": "Sublimation",
        "ask": "sublimation", "icon": "sublimation", "accent": "#38c6f4", "accent2": "#0b5c8a",
        "seo_title": "Sublimation Printing in Karachi – Full-Colour Sportswear & Polyester Printing",
        "seo_desc": "Sublimation printing in Karachi: photo-quality, full-colour and all-over prints on sportswear and polyester "
                    "that never crack or peel. Sample before bulk, 20+ years of experience.",
        "tagline": "Photo-quality colour that never cracks or peels.",
        "pitch_title": "Unlimited colour. Nothing to feel. Built to last.",
        "intro": "For full-colour, all-over designs, sublimation is unbeatable. Photos, gradients and every colour you can "
                 "imagine are printed edge to edge on sportswear and polyester garments – vivid, soft to the touch and "
                 "made to last, with nothing to crack or peel. A sample for your approval and quality checks on every lot "
                 "mean export-quality results and a fast turnaround, backed by 20+ years of experience.",
        "steps": [("Artwork & colour", "Our design team prepares your artwork and matches your colours."),
                  ("Full-colour printing", "Your design is printed in full colour, ready for sublimation."),
                  ("Sample for approval", "We print a sample on your fabric; bulk starts once you approve it."),
                  ("Sublimation production", "Your garments or fabric are sublimated lot by lot."),
                  ("Checked & delivered", "Every lot is quality-checked, counted and delivered with a challan.")],
        "best_for": ["Photos and gradients", "Full-colour all-over designs", "Sportswear and team kits",
                     "Polyester garments and fabric"],
        "works_on": ["Polyester", "Poly-rich blends", "White and light-coloured fabric"],
        "finish": "Nothing to feel – soft, breathable, wash-fast colour",
        "strengths": ["Unlimited colours and photographic detail", "Edge-to-edge, all-over prints",
                      "Never cracks or peels", "Soft, breathable fabric – nothing to feel",
                      "Perfect for sportswear and team kits"],
        "good_to_know": ["Made for polyester – for cotton, we also print DTF and screen printing in-house",
                         "Best on white and light fabric – for dark garments, ask about DTF"],
        "faq": [("Can you sublimate on cotton?",
                 "No – sublimation only bonds with polyester fibres. For cotton we'd suggest DTF or screen printing."),
                ("Will the colours crack or peel?",
                 "No. Sublimated colour is inside the fibre, so there's no layer to crack or peel. Ask for a sample to see it on your fabric."),
                ("Can you sublimate on dark garments?",
                 "Sublimation needs white or light fabric. For dark garments, DTF or screen printing work better.")],
        "facts": {"colours": "Unlimited, photo quality", "quantity": "Any quantity", "fabrics": "Polyester, light colours",
                  "dark": "No", "feel": "None – it's in the fibre", "setup": "Transfer paper"},
        # Showcase carousel – files in static/website/img/portfolio/sublimation/. Sample Pexels stock for now
        # (IDs 8504371, 40489930, 14944356, 37673784, 35854471, 6850777, 14819231) – swap in your own.
        "portfolio_title": "SEE SOME OF OUR SUBLIMATION WORK",
        "portfolio": [("01.jpg", "Polyester · vivid all-over colour"),
                      ("02.jpg", "Sports jerseys · full-colour designs"),
                      ("03.jpg", "Fabric · bold abstract all-over print"),
                      ("04.jpg", "T-shirt · full-colour flamingo print"),
                      ("05.jpg", "Fabric · repeat pattern on pink"),
                      ("06.jpg", "Fabric · rainbow colour blend"),
                      ("07.jpg", "Polyester · rich colour")],
    },
    {
        "slug": "dtf-printing", "photo": "website/img/photos/dtf-printing.jpg", "photo_alt": "Wide-format printer for digital transfers", "photo_pos": "center 60%", "chips": ["Any fabric", "No screens"],
        "vis": "Animation: a full-colour film print pressed onto a dark shirt, then the film peeled away.", "db": "DTF Printing", "name": "DTF printing", "short": "DTF printing",
        "ask": "DTF printing", "icon": "printer", "accent": "#ff6fb1", "accent2": "#8a1b55",
        "seo_title": "DTF Printing in Karachi – Full-Colour Direct-to-Film Printing",
        "seo_desc": "DTF (direct-to-film) printing in Karachi: detailed full-colour designs on cotton, polyester and blends, "
                    "light or dark garments – no screens needed. Sample before bulk, 20+ years of experience.",
        "tagline": "Full colour on any fabric, any colour – no screens.",
        "pitch_title": "Full colour. Any fabric. No screens.",
        "intro": "Detailed, full-colour artwork on almost any garment – that's DTF. Gradients, fine detail and vivid colour on "
                 "cotton, polyester and blends, on light and dark fabrics alike, with no screens and no screen charges. "
                 "A sample for your approval and quality checks on every lot mean export-quality results and a fast "
                 "turnaround, backed by 20+ years of experience.",
        "steps": [("Artwork prepared", "Our design team prepares your artwork for full-colour printing."),
                  ("Full-colour film print", "Your design is printed in full colour onto film, in-house."),
                  ("Sample for approval", "We press a sample on your garment; production starts once you approve it."),
                  ("Pressing", "Every print is pressed onto your garments, lot by lot."),
                  ("Checked & delivered", "Every lot is quality-checked, counted and delivered with a challan.")],
        "best_for": ["Detailed multi-colour artwork", "Full-colour prints on dark garments", "Small to medium runs",
                     "Orders with mixed fabrics"],
        "works_on": ["Cotton", "Polyester", "Blends", "Light and dark garments"],
        "finish": "Vivid colour with a soft, flexible feel",
        "strengths": ["No screens, so no screen charges", "Unlimited colours, gradients and fine detail",
                      "Bright, sharp colour on dark garments", "Works on cotton, polyester and blends",
                      "Great for small and medium quantities"],
        "good_to_know": ["Big runs of solid-colour designs? Our 14-colour screen printing machines give the best value",
                         "Soft, all-over colour on polyester? Ask about sublimation"],
        "faq": [("What does DTF stand for?",
                 "Direct-to-film. The design is printed onto film and then transferred to the garment with heat and pressure."),
                ("Is DTF good for dark garments?",
                 "Yes – DTF prints a white layer under the colours, so they stay bright on dark fabric."),
                ("DTF or screen printing?",
                 "For many colours or smaller quantities, DTF. For large runs of designs with up to 14 solid colours, screen printing.")],
        "facts": {"colours": "Unlimited, gradients", "quantity": "Small to medium", "fabrics": "Almost any fabric",
                  "dark": "Yes", "feel": "Soft, flexible", "setup": "No screens"},
        # Showcase carousel – files in static/website/img/portfolio/dtf-printing/. Sample Pexels stock for now
        # (IDs 15170524, 40454884, 9787523, 1254394, 36843247, 2112636, 15404590) – swap in your own.
        "portfolio_title": "SEE SOME OF OUR DTF PRINTING WORK",
        "portfolio": [("01.jpg", "Tote bag · all-over illustration"),
                      ("02.jpg", "Sweatshirt · full-colour print on dark"),
                      ("03.jpg", "Tote bags · colourful artwork"),
                      ("04.jpg", "T-shirt · detailed all-over graphic"),
                      ("05.jpg", "T-shirt · fine-line illustration"),
                      ("06.jpg", "T-shirt · art print"),
                      ("07.jpg", "Sweatshirt · printed text")],
    },
]


BY_SLUG = {t["slug"]: t for t in TECHNIQUES}

# Social accounts – shown in the footer and told to Google / AI tools ("sameAs") as the business's official profiles.
SOCIAL = [("Instagram", "https://www.instagram.com/mehran_prints/", "instagram"),
          ("YouTube", "https://www.youtube.com/@MehranScreenPrints", "youtube")]

COMPARE_ROWS = [("colours", "Colours & detail"), ("quantity", "Best for quantity"), ("fabrics", "Fabrics"),
                ("dark", "Dark garments"), ("feel", "Feel"), ("setup", "Setup")]

# "Which method suits my order?" – each answer adds points to the methods it suits (negative: less suited).
# A text instead of points rules a method out, with that text as the reason. "pro" / "con" explain the result.
S, T, U, H, D = "screen-printing", "table-printing", "sublimation", "heat-transfer", "dtf-printing"
FINDER = [
    {"key": "item", "q": "What are you printing on?", "opts": [
        {"key": "garment", "label": "Garments", "pts": {S: 2, H: 1, D: 1, U: 1}, "pro": "Suits garments", "con": ""},
        {"key": "fabric", "label": "Fabric or cut panels", "pts": {T: 4, U: 1, H: -3, D: -3},
         "pro": "Prints fabric and panels before stitching", "con": "Not made for fabric by the metre"},
        {"key": "towel", "label": "Towels", "pts": {T: 3, S: 1, H: -1, D: -1, U: -1}, "pro": "Suits towels",
         "con": "Less suited to towels"}]},
    {"key": "fabric", "q": "Which fabric?", "opts": [
        {"key": "cotton", "label": "Cotton", "pts": {S: 2, D: 2, T: 1, H: 1, U: "Sublimation only works on polyester"},
         "pro": "Works well on cotton", "con": ""},
        {"key": "poly", "label": "Polyester", "pts": {U: 4, D: 1, H: 1}, "pro": "Made for polyester", "con": ""},
        {"key": "blend", "label": "Blend", "pts": {D: 2, S: 1, H: 1, U: -1}, "pro": "Works on blends",
         "con": "Colours come out softer on blends"},
        {"key": "unsure", "label": "Not sure", "pts": {}, "pro": "", "con": ""}]},
    {"key": "colour", "q": "Garment / fabric colour", "opts": [
        {"key": "light", "label": "White or light", "pts": {U: 1}, "pro": "", "con": ""},
        {"key": "dark", "label": "Dark", "pts": {D: 2, S: 1, H: 1, U: "Sublimation can't print on dark fabric"},
         "pro": "Stays bright on dark fabric", "con": ""}]},
    {"key": "design", "q": "What's the design like?", "opts": [
        {"key": "solid", "label": "Logo or text, few colours", "pts": {S: 3, T: 2, H: 1},
         "pro": "Great for logos and solid colours", "con": ""},
        {"key": "multi", "label": "Many colours", "pts": {D: 3, U: 2, S: 2, T: 2}, "pro": "Handles many colours", "con": ""},
        {"key": "photo", "label": "Photo or gradients", "pts": {U: 3, D: 3, S: -2, T: -2, H: -1},
         "pro": "Handles photos and gradients", "con": "Photos and gradients are harder"}]},
    {"key": "qty", "q": "How many pieces?", "opts": [
        {"key": "small", "label": "Under 100", "pts": {H: 3, D: 3, U: 1, S: -2, T: -1},
         "pro": "Quick to set up for a short run", "con": "Costs more per piece on short runs"},
        {"key": "mid", "label": "100 – 1,000", "pts": {D: 2, S: 1, U: 1, H: 1, T: 1}, "pro": "Suits medium runs", "con": ""},
        {"key": "big", "label": "1,000 or more", "pts": {S: 4, T: 2, U: 1, D: -1, H: -2},
         "pro": "Economical on large runs", "con": "Less economical on large runs"}]},
    {"key": "size", "q": "Print size", "opts": [
        {"key": "small", "label": "Small – logo, label, name", "pts": {H: 3, D: 2, S: 1, T: -2},
         "pro": "Ideal for small prints", "con": "Better for larger prints"},
        {"key": "std", "label": "Front or back print", "pts": {S: 1, D: 1, U: 1}, "pro": "", "con": ""},
        {"key": "all", "label": "Large or all-over", "pts": {T: 3, U: 3, S: -1, H: -3, D: -2},
         "pro": "Covers large and all-over areas", "con": "Not made for all-over prints"}]},
]

# The scrolling photo band: (file in static/website/img/photos/, caption)
STRIP = [
    ("strip-1.jpg", "Finishing and packing on the factory floor"),
    ("strip-2.jpg", "Screen printing by hand"),
    ("strip-3.jpg", "Screens stacked and ready"),
    ("strip-4.jpg", "Checking pieces before packing"),
    ("strip-5.jpg", "Lining up a screen"),
    ("strip-6.jpg", "Counting finished pieces"),
    ("strip-7.jpg", "Printing a T-shirt run"),
    ("strip-8.jpg", "Folding and quality control"),
    ("strip-9.jpg", "Fabric laid out for production"),
    ("strip-10.jpg", "Sorting finished goods"),
]

PRODUCTS = [("tshirt", "T-shirts"), ("hoodie", "Hoodies"), ("trousers", "Trousers"), ("jacket", "Jackets"),
            ("towel", "Towels"), ("fabric", "Fabric")]

STEPS = [
    ("design", "Send your design", "Share the artwork, garment, colours and quantity on WhatsApp or email."),
    ("receipt", "Get a quotation", "A clear rate per piece, screen charges and delivery time."),
    ("screens", "Screens & sample", "We make the screens in-house and print a sample on your fabric."),
    ("approved", "You approve", "Check the sample. Comments? We adjust and re-sample until it is right."),
    ("production", "Bulk production", "Your stock is printed on our machines, lot by lot, and tracked throughout."),
    ("truck", "Checked & delivered", "Quality checked, counted and delivered with a challan."),
]
CHECKS = [("wash", "Wash fastness"), ("crack", "Crack test"), ("durability", "Durability"), ("feel", "Hand feel")]


def general_faq(bp):
    """Answers follow the terms printed on our quotations."""
    return [
        ("How do I get a quotation?",
         "Fill in the form on this page or WhatsApp us with the garment, printing method, quantity and a picture of the "
         "design. Your quotation shows the rate per piece, screen charges and the delivery time."),
        ("Do you supply the garments or fabric?",
         "Usually you send us your garments or fabric and we print them. Tell us if you need something different."),
        ("Will I see a sample before bulk printing?",
         "Yes. We print a sample on your fabric first. If you have comments, we adjust and re-sample until you approve it."),
        ("How long does bulk printing take?",
         "It depends on the design and the quantity. Your quotation states the delivery time, counted from sample approval "
         "and receipt of your bulk stock."),
        ("What are the payment terms?",
         "Normally 50% advance and the balance on delivery. The terms are confirmed on your quotation."),
        ("Where do I send my purchase order?",
         f"Email your PO to {bp.email}." if bp.email else "Send your PO on WhatsApp or by email."),
        ("What artwork should I send?",
         "Any clear picture of the design is enough to get a quotation. For production we'll ask for the artwork file, "
         "or our design team prepares the colour separations for you."),
    ]
