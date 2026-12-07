"""Libreria dei prompt di montaggio, classificati come su shortyedit.com (categorie, sottocategorie, tipi di brief).

I testi dei prompt sono scritti da noi in italiano per il Montaggio AI di Studio AB Video: del sito riprendiamo
solo la classificazione (nomi delle categorie, tipi di brief, durata e formato indicativi).
Uso: python tools/prompt_library.py  ->  app/src/prompts.js  e  tools/prompt_library.json
"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# (titolo, durata in secondi, formato, prompt)
CATS = []


def cat(cid, nome, sito, sub, brief, nota=""):
    CATS.append({"id": cid, "nome": nome, "sito": sito, "sottocategorie": sub, "nota": nota,
                 "brief": [{"titolo": t, "durata": d, "formato": f, "prompt": p} for t, d, f, p in brief]})


# ------------------------------------------------------------------ IMMOBILIARE (pagine /real-estate)
cat("immobiliare", "Immobiliare – annunci", "Real estate listings",
    ["Vendita", "Affitto", "Open house", "Lusso / off market", "Nuova costruzione"],
    [
        ("Reel «Appena in vendita»", 20, "9:16",
         "Reel verticale di 20 secondi con le clip del sopralluogo. Ordine: facciata, ingresso, soggiorno, cucina, "
         "camera principale, esterno o vista. Mostra i dati principali (m², locali, bagni, prezzo) come etichette "
         "pulite che compaiono una alla volta. Tagli a tempo di musica, nome di ogni ambiente in sovrimpressione, "
         "chiusura con il mio cartello contatti. Non modificare stanze né viste reali."),
        ("Tour completo per il sito", 60, "16:9",
         "Video orizzontale per la pagina dell'immobile: prima le inquadrature larghe di ogni ambiente, poi i "
         "dettagli. Ritmo calmo, dissolvenze morbide, nessun effetto veloce. Etichetta discreta con il nome di "
         "ogni ambiente. Chiudi con planimetria o vista esterna e i miei contatti."),
        ("Annuncio affitto", 30, "9:16",
         "Reel per affitto: apri con l'ambiente più luminoso, poi le stanze in ordine di visita con piccole "
         "etichette numerate. Look caldo e naturale. Metti in evidenza canone, disponibilità e arredamento. "
         "Chiusura con l'invito a prenotare la visita."),
        ("Open house", 20, "9:16",
         "Video per l'open house: 3-4 inquadrature migliori dell'immobile, poi data, orario e indirizzo scritti "
         "grandi e ben leggibili, ripetuti nel finale. Ritmo vivace ma pulito."),
        ("Versione senza marchio", 30, "9:16",
         "Stesso tour ma senza nomi, loghi, contatti né cartelli promozionali: solo immagini, nomi degli ambienti "
         "e dati dell'immobile. Serve da inviare a colleghi o portali che non accettano il marchio."),
        ("Off market riservato", 30, "9:16",
         "Video elegante e discreto per un immobile off market: niente indirizzo, niente viste che rendano "
         "riconoscibile la facciata o la via. Dettagli di materiali, luce, spazi e vista. Testo d'apertura "
         "«Opportunità riservata», chiusura con «Informazioni solo su richiesta» e i miei contatti."),
        ("Agente in camera + tour", 45, "9:16",
         "Apri con me che parlo in camera (togli pause ed esitazioni), poi le immagini dell'immobile che illustrano "
         "quello che dico, nello stesso ordine. Sottotitoli dinamici sulle mie parole. Chiudi di nuovo su di me "
         "con l'invito a contattarmi."),
        ("Tre video da un immobile", 45, "16:9",
         "Dalle stesse clip prepara una panoramica orizzontale per il sito; poi esporta anche il formato 9:16 "
         "per i social. Stesso ordine degli ambienti, testi adattati a ciascun formato."),
    ], nota="Per gli annunci immobiliari usa anche lo strumento dedicato «Annuncio immobiliare».")

cat("immobiliare_stili", "Immobiliare – stili", "Real estate · community edits",
    ["Villa", "Attico", "Casa sul lago", "Chalet", "Casale"],
    [
        ("Dal giorno alla sera", 16, "9:16", "Alterna la stessa inquadratura di giorno e al crepuscolo con un passaggio netto, poi volo sopra piscina e giardino. Musica d'atmosfera."),
        ("Arrivo all'ora d'oro", 20, "16:9", "Arrivo all'immobile con luce radente del tramonto, salita delle scale, ingresso nel salotto. Movimenti lenti e caldi."),
        ("Cucina d'atmosfera", 20, "9:16", "Tour dai toni scuri e contrastati con passaggi a frusta (whip) tra un ambiente e l'altro, partendo dalla cucina."),
        ("Attraverso le porte", 17, "9:16", "Ogni passaggio avviene attraversando una porta: soggiorno, camera, cucina. Movimento continuo in avanti."),
        ("Prezzo in apertura", 29, "9:16", "Apri con il prezzo grande al centro, poi facciata e vista sul lago o sul paesaggio, poi gli interni."),
        ("Villa con vista mare", 16, "16:9", "Tour della villa che chiude con il tramonto sul mare dalla terrazza. Ritmo lento, look caldo."),
        ("Dall'alto agli interni", 14, "9:16", "Parti dalla ripresa aerea dell'edificio e scendi fino a entrare negli interni, senza stacchi bruschi."),
        ("Lucernario e piscina", 14, "9:16", "Tre momenti: luce dal lucernario, piscina, terrazza. Tagli a tempo, finale sulla terrazza."),
        ("Dati scritti negli ambienti", 30, "16:9", "Scrivi i dati dell'immobile dentro le stanze, come se fossero sulle pareti: superficie, camere, bagni, uno per ambiente."),
        ("Indirizzo e stanze", 12, "9:16", "Indirizzo o zona in apertura, poi ogni stanza con il suo nome in sovrimpressione. Look autunnale caldo."),
        ("Lago dal giorno alla notte", 21, "9:16", "La casa sul lago passa dal giorno alla notte: luci interne che si accendono, riflessi sull'acqua."),
        ("Prima pagina di giornale", 16, "16:9", "L'immobile appare come foto di copertina su una prima pagina di giornale, poi il video si apre a tutto schermo sul tour."),
        ("Interni poi drone", 14, "9:16", "Prima gli interni, poi le riprese aeree di giardino e piscina come gran finale."),
        ("Villa bianca moderna", 14, "9:16", "Tour pulito e luminoso di architettura moderna, chiusura con la vista dall'alto."),
        ("Arrivo in grande stile", 16, "9:16", "Arrivo spettacolare (elicottero, auto o barca se presenti nelle clip), scalinata, tramonto."),
        ("Casa nel bosco", 19, "16:9", "Riprese aeree sul bosco, titolo con la via o la località scritto sopra il paesaggio, poi l'edificio."),
        ("Chalet d'inverno", 10, "16:9", "Chalet innevato al crepuscolo, luci calde alle finestre, pochi tagli e lenti."),
        ("Indirizzo sullo skyline", 17, "9:16", "La zona o l'indirizzo compare sopra lo skyline della città, poi si entra nell'attico fino alla terrazza."),
        ("Ti sta chiamando", 15, "9:16", "Apri con una finta chiamata in arrivo «La tua nuova casa ti sta chiamando», poi tour veloce con sottotitoli."),
        ("Il grande ingresso", 12, "9:16", "Tour di un attico con il nome di ogni spazio scritto in elegante maiuscolo."),
        ("Architettura e luce", 13, "9:16", "Tour architettonico: linee, luce, materiali, con passaggi a frusta."),
        ("Tenuta di notte", 10, "9:16", "Tenuta al crepuscolo: ripresa aerea, piscina illuminata, facciata. Breve e d'impatto."),
        ("Lampi di luce bianca", 12, "9:16", "Dalla piscina al drone, con transizioni a lampo di luce bianca tra una scena e l'altra."),
        ("Fronte e retro", 12, "9:16", "Confronto tra facciata principale e lato giardino, con etichette «Fronte» e «Retro»."),
        ("Film panoramico", 14, "21:9", "Film ultra-panoramico della casa, ritmo lento, logo solo nel finale."),
        ("Tagli triangolari al tramonto", 12, "16:9", "Casa al crepuscolo con transizioni a forma geometrica e chiusura aerea."),
        ("Architettura in cornice", 11, "16:9", "La casa vista attraverso una cornice (porta, finestra, pergola), poi si avanza oltre la cornice."),
        ("Parola per parola", 6, "16:9", "Intro brevissima: una frase che compare parola per parola sopra le immagini della villa."),
        ("Studio d'interni", 12, "4:3", "Reel di interior design: dettagli di arredi e materiali, nome dello studio che compare in dissolvenza."),
        ("Intro stroboscopica", 3, "16:9", "Intro di 3 secondi in bianco e nero con lampi rapidi, da mettere prima del tour."),
    ], nota="Stili ripresi dagli esempi della community su shortyedit.com/real-estate, descritti con parole nostre.")

# ------------------------------------------------------------------ 19 CATEGORIE DEL SITO
cat("venues-stays", "Soggiorni, piscine e location", "Stays, pools & venue tours",
    ["Case vacanza", "Ville al mare", "Boutique hotel", "Agriturismi e country house", "Location per matrimoni"],
    [
        ("Percorso d'arrivo", 30, "9:16", "Segui il percorso reale dell'ospite dall'ingresso fino alla camera o allo spazio principale, in ordine, senza salti."),
        ("Rivelazione della vista", 20, "9:16", "Parti dall'interno e lascia il tempo giusto al passaggio verso la vista esterna: è il momento clou, non tagliarlo."),
        ("Un solo servizio", 25, "9:16", "Concentrati su un solo servizio (piscina, spa, colazione, terrazza): dettagli e uso reale da parte degli ospiti."),
        ("Invito a prenotare", 20, "9:16", "Racconta in breve l'esperienza del soggiorno e chiudi con le informazioni per prenotare, ben leggibili."),
        ("Atmosfera serale", 25, "9:16", "Luci della sera, spazi comuni, momenti di relax: ritmo lento e look caldo."),
        ("Tour senza testo", 30, "9:16", "Tour completo senza didascalie, titoli né loghi: solo immagini e suono."),
        ("Storia della visita", 40, "9:16", "Mini storia: arrivo, un'attività, una scena finale che chiude il soggiorno."),
        ("Allestimento prima/dopo", 25, "9:16", "Mostra lo spazio prima e dopo la preparazione o l'allestimento, dalla stessa angolazione."),
        ("Tour per il sito", 45, "16:9", "Inquadrature larghe per far capire disposizione degli spazi e dintorni, ritmo calmo."),
        ("Aggiornamento di stagione", 25, "9:16", "Usa solo riprese recenti della stagione attuale e aggiorna date e offerte nel finale."),
    ])

cat("event-promos", "Biglietti e teaser di eventi", "Event tickets & teasers",
    ["Serate in discoteca", "Festival universitari", "DJ ospiti", "Serate di musica dal vivo", "Workshop di danza"],
    [
        ("Lancio biglietti", 20, "9:16", "Apri con i momenti migliori dell'edizione passata, poi annuncia la prossima data e dove comprare i biglietti."),
        ("Annuncio del programma", 25, "9:16", "Presenta il programma confermato abbinando a ogni artista o istruttore la sua clip."),
        ("Presentazione del locale", 25, "9:16", "Entra dall'ingresso, mostra cosa succede dentro e chiudi con l'invito a partecipare."),
        ("Promemoria biglietti", 15, "9:16", "Un solo motivo per venire, poi data e messaggio sui biglietti chiaro e leggibile."),
        ("Apertura con esibizione", 20, "9:16", "Apri con un'esibizione intera, poi nome dell'evento, luogo e data."),
        ("Reazioni del pubblico", 20, "9:16", "Reazioni reali del pubblico collegate al momento dell'esibizione che le ha provocate."),
        ("Cosa si fa all'evento", 30, "9:16", "Spiega a chi non c'è mai stato cosa si può fare all'evento, poi l'invito."),
        ("Teaser senza testo", 20, "9:16", "Teaser solo immagini e musica, lasciando spazio per aggiungere date e biglietti."),
        ("Storia per le prenotazioni", 15, "9:16", "Un solo motivo per partecipare e tempo sufficiente per leggere il messaggio di prenotazione."),
        ("Annuncio del prossimo evento", 25, "9:16", "Nuove clip nello stesso stile del video precedente, con i dati confermati del prossimo evento."),
    ])

cat("event-recaps", "Racconti di eventi e community", "Event recaps & community",
    ["Giornate sportive", "Incontri al femminile", "Pickleball", "Bocce", "Conferenze aziendali"],
    [
        ("Racconto completo", 40, "9:16", "Racconta la giornata dall'arrivo alla chiusura seguendo le attività principali in ordine."),
        ("Reazioni dei partecipanti", 30, "9:16", "Apri con una reazione spontanea, poi mostra l'attività e le persone coinvolte."),
        ("Momenti delle attività", 45, "9:16", "Un momento per ogni attività registrata, così si segue tutta la giornata."),
        ("Foto e video insieme", 60, "9:16", "Unisci foto e clip in un'unica storia dell'evento, in ordine cronologico."),
        ("Racconto con discorso", 45, "9:16", "Costruisci il video attorno a un discorso registrato, illustrato con le clip dell'evento."),
        ("Racconto senza testo", 35, "9:16", "Solo immagini e audio, senza titoli né sottotitoli."),
        ("Dietro le quinte", 35, "9:16", "Allestimento e persone (staff, volontari) che hanno reso possibile l'evento."),
        ("Momenti salienti brevi", 20, "9:16", "Un'attività completa e alcune reazioni collegate, conciso."),
        ("Racconto per il sito", 60, "16:9", "Inquadrature larghe che mostrano bene persone, ambiente e attività principali."),
        ("Serie di eventi", 40, "9:16", "Stessa introduzione degli episodi precedenti, con attività, persone e chiusura di questo evento."),
    ])

cat("restaurant-reels", "Ristoranti, caffè e bar", "Restaurants, cafés & bars",
    ["Bistrot", "Cocktail bar", "Feste al ristorante", "Caffetterie", "Menu di stagione"],
    [
        ("Dalla preparazione al servizio", 25, "9:16", "Segui un piatto o un drink dalla preparazione fino al servizio in tavola."),
        ("Atmosfera senza testo", 20, "9:16", "Preparazione, dettagli di cibo e bevande, atmosfera del locale, senza testo."),
        ("Il piatto firma", 20, "9:16", "Una sola specialità: preparazione e chiusura sulla porzione servita."),
        ("Esperienza del cliente", 30, "9:16", "Il percorso del cliente dall'arrivo fino al piatto o al drink."),
        ("Promozione del menu", 20, "9:16", "Metti in evidenza una voce del menu e chiudi con offerta e informazioni per prenotare."),
        ("Gesto tecnico in primo piano", 25, "9:16", "Tieni visibile il gesto tecnico in cucina o al banco prima della presentazione finale."),
        ("Due voci del menu", 30, "9:16", "Due piatti o drink presentati separatamente, ciascuno con il suo nome corretto."),
        ("Invito al weekend", 20, "9:16", "Cibo, bevande e ambiente, poi le informazioni per il weekend."),
        ("Video per tutti i canali", 30, "9:16", "Tieni cibo e testi lontano dai bordi, così il video funziona su ogni social."),
        ("Festa di un traguardo", 30, "9:16", "Locale e menu insieme a una celebrazione reale per un traguardo confermato."),
    ])

cat("weddings-proposals", "Matrimoni, proposte e anniversari", "Weddings, proposals & anniversaries",
    ["Proposte di matrimonio", "Matrimoni", "Anniversari", "Fidanzamenti", "Portfolio wedding planner"],
    [
        ("Reazioni autentiche", 25, "9:16", "Tieni la prima reazione vera e mostra il momento che l'ha provocata."),
        ("Storia della celebrazione", 45, "9:16", "In ordine cronologico, dall'ambientazione alla conclusione."),
        ("Preparativi e dettagli", 30, "9:16", "Preparativi, allestimento e risultato finale."),
        ("Ricordo foto e video", 60, "9:16", "Foto scelte e clip insieme, rispettando l'ordine di persone e momenti."),
        ("Reel breve", 20, "9:16", "Un solo momento emozionante fino alla reazione o alla festa."),
        ("Film senza testo", 40, "9:16", "Solo immagini e audio, senza titoli né didascalie."),
        ("Le loro parole", 50, "9:16", "Costruisci il video attorno a un discorso, brindisi o promessa, completo."),
        ("Dettagli e decorazioni", 30, "9:16", "Fiori, ricordi e dettagli collegati alle persone e ai momenti a cui appartengono."),
        ("Momenti nostalgici", 45, "9:16", "Ritmo dolce, momenti spontanei, volti e gesti importanti sempre chiari."),
        ("Versione per la revisione", 35, "9:16", "Prepara il video per la revisione e correggi il titolo o il nome indicato."),
    ])

cat("fashion-campaigns", "Lanci e collezioni moda", "Fashion launches & collections",
    ["Couture", "Abbigliamento sportivo", "Vintage d'archivio", "Streetwear", "Accessori"],
    [
        ("Presentazione della collezione", 30, "9:16", "Capo o accessorio con inquadrature intere, dettagli e movimento."),
        ("Movimento e tessuto", 25, "9:16", "Montaggio costruito su passi, giri e movimento del tessuto."),
        ("Un look completo", 20, "9:16", "Dal look intero ai dettagli e ritorno al look intero."),
        ("Primi piani di prodotto", 25, "9:16", "Collega i dettagli di materiale e lavorazione alla vista completa."),
        ("Dietro le quinte", 30, "9:16", "Preparazione e momenti del set prima del look finale."),
        ("Campagna senza testo", 25, "9:16", "Nessun titolo né didascalia, pronto per la grafica del marchio."),
        ("Storia di lancio", 15, "9:16", "Un look o accessorio e chiusura con il messaggio di lancio."),
        ("Condizioni del capo", 30, "9:16", "Mostra condizioni e dettagli senza tagli rapidi che li nascondano."),
        ("Serie settimanale", 25, "9:16", "Stile di montaggio costante, una sequenza per ogni nuovo look."),
        ("Correzione titoli e grafiche", 30, "9:16", "Mantieni il capo visibile e modifica solo il titolo o la grafica indicati."),
    ])

cat("beauty-nails", "Bellezza, unghie e salone", "Beauty, nail art & salon footage",
    ["Smalto", "Nail art", "Video del salone", "Trucco", "Acconciature"],
    [
        ("Prima, processo, risultato", 25, "9:16", "Aspetto iniziale, un passaggio di applicazione e il risultato finale."),
        ("Tecnica in primo piano", 20, "9:16", "Inquadratura ravvicinata dell'applicazione, poi il risultato."),
        ("Risultato finale", 20, "9:16", "Apri con il lavoro finito, poi dettagli e movimento naturale."),
        ("Tutorial passo passo", 45, "9:16", "Tecnica in ordine, con ogni spiegazione allineata al gesto mostrato."),
        ("Prodotto in uso", 25, "9:16", "Prodotto o strumento mostrato mentre si usa, poi il risultato."),
        ("Video senza testo", 20, "9:16", "Dall'inizio al risultato senza didascalie, titoli o loghi."),
        ("Invito all'appuntamento", 25, "9:16", "Servizio e risultato, poi le informazioni per prenotare."),
        ("Confronto prima/dopo", 20, "9:16", "Stessa persona da angolazioni simili per far vedere il cambiamento."),
        ("Montaggio da riferimento", 25, "9:16", "Ritmo preso dal video di riferimento, con i tuoi passaggi e il tuo risultato."),
        ("Vetrina settimanale", 25, "9:16", "Un appuntamento dall'inizio alla fine nello stile abituale del portfolio."),
    ])

cat("fashion-education", "Lezioni di stile e spiegazioni visive", "Fashion lessons & visual explanations",
    ["Scollature", "Sovrapposizioni", "Colori", "Pantaloni e proporzioni", "Accessori"],
    [
        ("Tre esempi di stile", 50, "9:16", "Tre esempi, ciascuno con la sua spiegazione e una vista chiara dell'outfit."),
        ("Frecce ed etichette", 45, "9:16", "Frecce o etichette sul dettaglio di cui sta parlando chi spiega."),
        ("Lezione narrata", 45, "9:16", "Spiegazione intatta, inquadrature abbinate a ogni consiglio."),
        ("Confronto tra outfit", 40, "9:16", "Inquadrature simili per far notare la differenza tra due outfit."),
        ("Un solo consiglio", 30, "9:16", "Un consiglio, dimostrazione semplice da seguire."),
        ("Lezione senza sottotitoli", 35, "9:16", "Dimostrazione e spiegazione originali, senza sottotitoli aggiunti."),
        ("Domanda e dimostrazione", 35, "9:16", "Apri con una domanda, rispondi mostrando i tuoi esempi."),
        ("Dettaglio spiegato", 35, "9:16", "Dal look intero al dettaglio di cui si parla, poi ritorno al look."),
        ("Serie di lezioni", 45, "9:16", "Episodio che segue il formato della serie con contenuti propri."),
        ("Correzione didascalie", 40, "9:16", "Controlla il montaggio con il testo e correggi la didascalia o la grafica indicata."),
    ])

cat("product-demos", "Dimostrazioni di prodotto", "Physical product demonstrations",
    ["Accessori per bevande", "Dispositivi per la casa", "Skincare", "Orologi", "Gioielli"],
    [
        ("Prodotto in uso", 30, "9:16", "Quando serve, come si usa e chiusura sul risultato visibile."),
        ("Una sola funzione", 25, "9:16", "Una funzione visibile e dove si trova sul prodotto."),
        ("Apertura e primo uso", 35, "9:16", "Sequenza reale di apertura o preparazione fino al primo utilizzo."),
        ("Dal montaggio al risultato", 35, "9:16", "Montaggio, comandi o gesti in ordine prima del risultato."),
        ("Pubblicità breve", 15, "9:16", "Prodotto in uso, un solo beneficio e un invito all'azione."),
        ("Video senza testo", 25, "9:16", "Dimostrazione senza didascalie, titoli o loghi."),
        ("Dimensioni e maneggevolezza", 25, "9:16", "Prodotto tenuto in mano o indossato, per capirne misura e comodità."),
        ("Più angolazioni", 30, "9:16", "Viste d'insieme e primi piani dello stesso articolo."),
        ("Lancio del prodotto", 25, "9:16", "Il prodotto reale con il messaggio di lancio."),
        ("Correzione del titolo", 25, "9:16", "Correggi solo il titolo, la didascalia o la grafica indicati."),
    ])

cat("service-proof", "Servizi per la casa e risultati visibili", "Home services & visible results",
    ["Pulizia grondaie", "Sgombero rifiuti", "Pulizia esterni", "Disinfestazione", "Ristrutturazioni"],
    [
        ("Prima e dopo", 25, "9:16", "Lo stesso spazio prima e dopo il lavoro, dalla stessa angolazione."),
        ("Lavoro in corso", 35, "9:16", "Avanzamento del lavoro con almeno un'azione completa."),
        ("Risultato in apertura", 25, "9:16", "Apri con il lavoro finito, poi mostra com'era all'inizio."),
        ("Squadra al lavoro", 35, "9:16", "Presenta la squadra attraverso momenti reali di lavoro."),
        ("Risultati da vicino", 25, "9:16", "Confronto ravvicinato di una zona o superficie."),
        ("Richiesta preventivo", 25, "9:16", "Un lavoro reale e chiusura con come chiedere un preventivo."),
        ("Video senza testo", 30, "9:16", "Fasi del lavoro senza didascalie, titoli o loghi."),
        ("Aggiornamento lavori", 30, "9:16", "Fase attuale e cosa resta da fare (utile per i cantieri)."),
        ("Montaggio da riferimento", 25, "9:16", "Ritmo dal riferimento, sequenza reale del lavoro."),
        ("Serie di lavori finiti", 30, "9:16", "Formato portfolio: luogo, riprese e risultato di ogni lavoro."),
    ])

cat("software-game-demos", "Software, giochi e registrazioni schermo", "Software, games & screen recordings",
    ["Software per planimetrie", "Simulatori di drone", "Videogiochi", "Software musicali", "Dashboard e report"],
    [
        ("Inizio, azione, risultato", 30, "9:16", "Schermata iniziale, un'interazione completa e il risultato reale."),
        ("Una funzione", 35, "9:16", "Un solo comando o azione e il suo effetto."),
        ("Risultato in apertura", 20, "9:16", "Apri con il risultato, poi mostra l'azione che lo ha prodotto."),
        ("Momento breve", 20, "9:16", "Una funzione o un momento di gioco in un video breve."),
        ("Demo narrata", 45, "9:16", "Azioni a schermo abbinate alla spiegazione registrata."),
        ("Demo leggibile da telefono", 30, "9:16", "Ingrandisci comandi e dettagli perché si leggano sul telefono."),
        ("Video senza testo", 30, "9:16", "Montaggio chiaro senza didascalie, titoli o loghi."),
        ("Flusso di lavoro", 50, "9:16", "Situazione di partenza, passaggi registrati e risultato."),
        ("Montaggio da riferimento", 25, "9:16", "Ritmo dal riferimento, azioni e risultati reali."),
        ("Demo aggiornata", 35, "9:16", "Sostituisci riprese o etichette vecchie con quelle aggiornate."),
    ])

cat("expert-brand", "Esperti, fondatori e formazione", "Experts, founders & educational brands",
    ["Video del fondatore", "Consigli di orientamento", "Lezioni di lingua", "Lezioni di business", "Tutorial"],
    [
        ("Una domanda, una risposta", 40, "9:16", "Apri con una domanda reale e tieni tutta la spiegazione necessaria a rispondere."),
        ("Sottotitoli leggibili", 35, "9:16", "Sottotitoli brevi con le parole esatte, volto e immagini sempre leggibili."),
        ("Via pause e ripetizioni", 45, "9:16", "Togli silenzi e frasi ripetute, tieni i pensieri completi e le pause naturali."),
        ("Spiegazione con esempi", 45, "9:16", "Abbina ogni punto all'esempio o alla dimostrazione che lo illustra."),
        ("Presentazione del servizio", 25, "9:16", "Il servizio in pochi punti chiari e chiusura con il passo successivo."),
        ("Serie formativa", 45, "9:16", "Intro e chiusura abituali, spiegazione dell'episodio completa."),
        ("Discorso senza grafiche", 40, "9:16", "Discorso originale senza sottotitoli, titoli o grafiche aggiunti."),
        ("Storia personale", 45, "9:16", "Una frase personale autentica collegata a clip del tuo lavoro."),
        ("Montaggio da riferimento", 35, "9:16", "Ritmo o stile dei sottotitoli dal riferimento, parole ed esempi tuoi."),
        ("Correzione sottotitoli", 40, "9:16", "Confronta con il testo e correggi il sottotitolo o titolo indicato."),
    ], nota="Molto adatta ai video in cui parli tu (consigli su aste, NPL, off market).")

cat("interviews-reactions", "Interviste e reazioni", "Interviews & reaction formats",
    ["Interviste sui profumi", "Interviste in strada", "Interviste sportive", "Interviste al team", "Feedback sul prodotto"],
    [
        ("Una persona risponde", 35, "9:16", "Dalla domanda alla risposta completa e alla reazione finale di una persona."),
        ("Tre punti di vista", 50, "9:16", "Le risposte di tre persone, ogni frase con il suo autore."),
        ("Una domanda, tante risposte", 25, "9:16", "Fai la domanda una volta, poi alterna risposte brevi ma complete."),
        ("Apertura con reazione", 30, "9:16", "Apri con una reazione autentica, poi domanda e contesto."),
        ("Camera e telefono", 40, "9:16", "Usa le riprese da telefono solo dove si riferiscono alla stessa persona e allo stesso momento."),
        ("Risposte complete", 50, "9:16", "Frasi complete e pause significative."),
        ("Intervista senza didascalie", 40, "9:16", "Sequenza coerente con le voci originali, senza didascalie."),
        ("Serie di interviste", 40, "9:16", "Stile della serie, ritmo dato da risposte e reazioni dell'episodio."),
        ("Momento clou", 20, "9:16", "Una domanda, una risposta chiara e la reazione che segue."),
        ("Correzione nomi e didascalie", 35, "9:16", "Controlla nomi e didascalie e correggi l'errore indicato."),
    ])

cat("fitness-sports", "Fitness e movimenti ripresi", "Fitness classes & filmed movements",
    ["Lezioni di gruppo", "Creator fitness", "Istruttori", "Squadre sportive", "Sport da combattimento"],
    [
        ("Movimento completo", 25, "9:16", "Un esercizio visibile dall'inizio alla fine."),
        ("Invito alla lezione", 25, "9:16", "L'esperienza reale e chiusura con dettagli di lezione o prenotazione."),
        ("Spiegazione del coach", 40, "9:16", "Spiegazione registrata abbinata al movimento mostrato."),
        ("Due esercizi", 20, "9:16", "Due esercizi separati, ciascuno con inizio e fine chiari."),
        ("Allenamento di gruppo", 30, "9:16", "Esercizi e interazioni reali del gruppo per trasmettere l'atmosfera."),
        ("Allenamento senza testo", 25, "9:16", "Movimento facile da seguire, senza didascalie, titoli o loghi."),
        ("Tecnica da vicino", 35, "9:16", "Un dettaglio tecnico in primo piano collegato al movimento intero."),
        ("Diario di allenamento", 40, "9:16", "Esercizi e momenti della sessione, senza promettere risultati non mostrati."),
        ("Montaggio da riferimento", 25, "9:16", "Ritmo dal riferimento, esercizi sempre riconoscibili."),
        ("Serie settimanale", 30, "9:16", "Struttura abituale con gli esercizi e i momenti migliori della sessione."),
    ])

cat("travel-stories", "Viaggi e percorsi personali", "Travel routes & personal journeys",
    ["Escursioni", "Città di mare", "Montagna", "Passeggiate panoramiche", "Vlog di viaggio"],
    [
        ("Il viaggio fino alla meta", 40, "9:16", "Dal punto di partenza fino alla destinazione, in ordine."),
        ("Rivelazione della meta", 20, "9:16", "Costruisci l'attesa e poi metti in risalto la vista più forte."),
        ("Film senza testo", 35, "9:16", "Luoghi, persone e movimento raccontano da soli, senza testi."),
        ("Persone e luoghi", 35, "9:16", "Collega chi viaggia ai luoghi visitati."),
        ("Una sola esperienza", 25, "9:16", "Una passeggiata o un pasto, raccontati per intero."),
        ("Diario narrato", 45, "9:16", "Riflessioni registrate abbinate alle immagini dei luoghi descritti."),
        ("Foto e clip di viaggio", 50, "9:16", "Foto scelte e clip in movimento in un'unica storia."),
        ("Momenti lenti", 30, "9:16", "Lascia respirare paesaggi e movimenti di camera, tagli semplici."),
        ("Storia breve", 15, "9:16", "Scena iniziale, un momento del viaggio e la destinazione."),
        ("Serie di episodi", 35, "9:16", "Stile abituale con luoghi, persone e finale dell'episodio."),
    ])

cat("automotive-action", "Auto, moto e sport d'acqua", "Cars, motorcycles & water action",
    ["Rally", "Supercar", "Moto", "Moto d'acqua", "Giornate in pista"],
    [
        ("Passaggio completo", 20, "9:16", "Un solo passaggio intero, con arrivo e uscita, per seguire il veicolo."),
        ("Rivelazione del veicolo", 20, "9:16", "Da un dettaglio al veicolo intero, poi in movimento."),
        ("Suono originale", 20, "9:16", "Costruisci il video sui suoni originali di motore, acqua o ambiente."),
        ("Azione senza testo", 25, "9:16", "Veicolo e movimento chiari, senza didascalie, titoli o loghi."),
        ("Dalla preparazione all'azione", 20, "9:16", "Preparazione, azione registrata e finale reale."),
        ("Montaggio da riferimento", 30, "9:16", "Ritmo dal riferimento, veicoli e manovre riconoscibili."),
        ("Azione in verticale", 20, "9:16", "Veicolo o pilota sempre ben inquadrati in verticale."),
        ("Racconto della sessione", 40, "9:16", "Dalla preparazione all'azione fino al rientro."),
        ("Momento clou breve", 15, "9:16", "Una sola azione completa con un finale chiaro."),
        ("Correzione del titolo", 25, "9:16", "Correggi titolo o didascalia lasciando intatto il movimento."),
    ])

cat("personal-stories", "Ricordi di famiglia e vita quotidiana", "Family memories & everyday stories",
    ["Ricordi di famiglia", "Visite a casa", "Preparativi (get ready with me)", "Storie con amici", "Giornate di lavoro"],
    [
        ("Storia in ordine", 45, "9:16", "Momenti reali divisi in inizio, sviluppo e finale."),
        ("Attesa e sorpresa", 25, "9:16", "Prepara la situazione prima di mostrare la sorpresa o la reazione."),
        ("Tutte le foto scelte", 60, "9:16", "Includi ogni foto scelta e collegale con brevi clip."),
        ("Voci originali", 50, "9:16", "Conversazioni o racconti originali abbinati ai momenti giusti."),
        ("Film senza testo", 40, "9:16", "Solo immagini e audio, senza titoli né didascalie."),
        ("Una storia breve", 20, "9:16", "Un solo momento con inizio e fine chiari."),
        ("Ricordi nostalgici", 45, "9:16", "Ritmo lento, colori sobri, persone sempre riconoscibili."),
        ("Partenza e arrivo", 35, "9:16", "Preparativi, partenza, viaggio e arrivo in ordine."),
        ("Momenti di quiete", 30, "9:16", "Lascia durare un'espressione, una pausa o un movimento senza tagli inutili."),
        ("Correzione nome o luogo", 35, "9:16", "Correggi un nome o un luogo nel titolo, storia invariata."),
    ])

cat("music-culture", "Musica, spettacolo e cultura", "Music, performance & cultural stories",
    ["Produzione di beat", "Concerti", "Storia del cibo", "Danza", "Trailer con filmati d'archivio"],
    [
        ("Momento completo", 30, "9:16", "Una frase musicale, una sequenza o una scena intera con audio e finale originali."),
        ("Dal processo al risultato", 35, "9:16", "Preparazione registrata collegata al risultato che ha prodotto."),
        ("Dettagli nel contesto", 25, "9:16", "Un dettaglio in primo piano legato alla performance o alla spiegazione."),
        ("Storia narrata", 50, "9:16", "Narrazione registrata abbinata a riprese e immagini pertinenti."),
        ("Teaser breve", 20, "9:16", "Un momento e chiusura sulla sua conclusione reale."),
        ("Video senza testo", 30, "9:16", "Audio e contenuti originali, senza titoli."),
        ("Montaggio da riferimento", 35, "9:16", "Ritmo o stile dal riferimento, storia tua."),
        ("Serie creativa", 40, "9:16", "Intro e chiusura costanti, storia propria per ogni episodio."),
        ("Video per il sito", 60, "16:9", "Inquadrature più larghe per mostrare i dettagli su un sito."),
        ("Correzione titoli e grafiche", 35, "9:16", "Correggi un titolo o una grafica senza cambiare la storia."),
    ])

cat("agency-delivery", "Consegne ai clienti e revisioni", "Client deliverables & revision workflows",
    ["Campagne per attività locali", "Serie di interviste", "Casi studio di prodotto", "Social di location", "Clienti moda"],
    [
        ("Prima bozza per il cliente", 30, "9:16", "Apertura, messaggio principale e chiusura dal brief approvato."),
        ("Riferimento del cliente", 30, "9:16", "Ritmo o stile dei titoli dal riferimento, riprese e testi approvati del cliente."),
        ("Modifica richiesta", 30, "9:16", "Applica solo la modifica chiesta e lascia invariate le parti approvate."),
        ("Aggiornamento testi", 25, "9:16", "Sostituisci data o messaggio superati con il testo attuale."),
        ("Versione corta", 15, "9:16", "Un solo messaggio con le riprese che lo sostengono."),
        ("Versione senza grafiche", 30, "9:16", "Senza titoli, didascalie o loghi, da completare a cura del cliente."),
        ("Serie per il cliente", 30, "9:16", "Stile della serie approvato con nuove riprese."),
        ("Verifica affermazioni", 35, "9:16", "Ogni affermazione con la ripresa che la dimostra; togli quelle senza riscontro."),
        ("Versione orizzontale", 40, "16:9", "Inquadratura larga per dimostrazioni o interazioni."),
        ("Versione per la revisione", 35, "9:16", "Ultimo testo approvato e fatti ancora da confermare segnalati."),
    ], nota="Utile quando prepari video per un cliente (proprietà, SGR, collega) e devi fare più versioni.")

# ------------------------------------------------------------------ PRODOTTI E OFFERTE (20 gruppi)
PRODOTTI = [
    ("Pacchetti luna di miele", "Video per un pacchetto luna di miele: luoghi, momenti di coppia, cosa è incluso, chiusura con prezzo e come prenotare."),
    ("Vacanze in famiglia", "Video per una vacanza in famiglia: attività per i bambini, camere, servizi, chiusura con l'offerta."),
    ("Tour ed esperienze", "Video per un tour o un'esperienza: cosa si vive passo per passo, durata, punto d'incontro, prenotazione."),
    ("Prodotti e kit per unghie", "Video del kit: contenuto, applicazione, risultato, invito all'acquisto."),
    ("Skincare e trucco", "Video del prodotto: texture, applicazione, risultato sulla pelle, beneficio principale."),
    ("Appuntamenti in salone", "Video di un trattamento specifico: prima, durante, dopo, durata e prenotazione."),
    ("Abbigliamento e accessori", "Video del capo: vestibilità, dettagli, abbinamenti, prezzo e dove acquistarlo."),
    ("Gioielli e regali personalizzati", "Video del gioiello: dettagli, personalizzazione, confezione regalo, scadenza per ordinare."),
    ("Festa del papà", "Video per la Festa del papà: il prodotto o l'esperienza come regalo, data e offerta."),
    ("Black Friday", "Video per il Black Friday: prodotti in offerta, sconto ben visibile, scadenza."),
    ("Ringraziamento", "Video per una cena o un'offerta del Ringraziamento: menu, tavola, prenotazione."),
    ("Regali di Natale", "Video natalizio: idee regalo, atmosfera, ultimi giorni utili per ordinare."),
    ("Menu delle feste", "Video del menu delle feste: piatti, prezzo a persona, prenotazione."),
    ("Casa: contenitori e arredo", "Video del prodotto per la casa: prima e dopo nell'ambiente, misure, prezzo."),
    ("Cucina e caffè", "Video dell'utensile o del caffè: preparazione, risultato, beneficio."),
    ("Prodotti per animali", "Video del prodotto con l'animale che lo usa, beneficio, dove comprarlo."),
    ("Corsi e coaching", "Video del corso: cosa si impara, per chi è, come iscriversi."),
    ("Servizi locali su appuntamento", "Video del servizio: lavoro reale, risultato, come prenotare."),
    ("Immobili e spazi prenotabili", "Video dell'immobile o dello spazio: ambienti principali, servizi, disponibilità e contatti."),
    ("Dimostrazioni di software", "Video di una funzione del software: problema, azione, risultato."),
]
cat("products", "Prodotti e offerte", "Products & offers",
    ["San Valentino", "Festa della mamma", "Natale", "Black Friday", "Matrimoni e luna di miele"],
    [(t, 30, "9:16", p) for t, p in PRODOTTI],
    nota="Il sito ha 20 gruppi di prodotti; qui un prompt di partenza per ciascuno. Le sottocategorie sono le ricorrenze.")

# ------------------------------------------------------------------ OPERAZIONI DI EDITING E FORMATI (22 gruppi)
EDITING = [
    ("Video per i social", 30, "9:16", "Montaggio verticale veloce con titolo di aggancio nei primi 2 secondi e sottotitoli dinamici."),
    ("Pubblicità e demo di prodotto", 20, "9:16", "Annuncio con aggancio, beneficio principale, prova visiva e invito all'azione finale."),
    ("Comunicazione aziendale", 45, "16:9", "Video istituzionale sobrio: messaggio chiaro, persone e luoghi reali, logo nel finale."),
    ("Tutorial e formazione", 60, "16:9", "Spiegazione in passaggi numerati, ogni passaggio con la sua ripresa, sottotitoli classici."),
    ("Celebrazioni personali", 45, "9:16", "Racconto emozionante di una festa con foto e clip, musica dolce."),
    ("Inviti", 15, "9:16", "Invito con data, ora e luogo ben leggibili e immagini dell'occasione."),
    ("Messaggi stagionali", 15, "9:16", "Auguri di stagione con immagini del tuo lavoro e i tuoi contatti."),
    ("Storie dei creator", 45, "9:16", "Racconto in prima persona con te in camera e clip che illustrano."),
    ("Musica e danza", 30, "9:16", "Tagli a tempo di musica, movimenti mai interrotti a metà."),
    ("Highlights di gioco", 20, "9:16", "I momenti migliori, ognuno completo, con finale chiaro."),
    ("Highlights sportivi", 20, "9:16", "Azioni complete e reazioni, ritmo crescente."),
    ("Intro e outro", 5, "16:9", "Sigla breve con logo e titolo, da mettere all'inizio o alla fine dei video."),
    ("Foto e slideshow", 30, "9:16", "Sequenza di foto con lento effetto di avvicinamento e dissolvenze morbide."),
    ("Layout e sovrimpressioni", 30, "9:16", "Schermo diviso o immagine nell'immagine per mostrare due cose insieme."),
    ("Ritaglio, formato e rotazione", 30, "9:16", "Adatta il video al nuovo formato seguendo il soggetto principale."),
    ("Taglio, accorcia e unisci", 30, "9:16", "Unisci le clip, togli le parti inutili e tieni solo i momenti migliori."),
    ("Parlato e sottotitoli", 45, "9:16", "Togli pause ed esitazioni e aggiungi sottotitoli fedeli al parlato."),
    ("Titoli e grafiche", 30, "9:16", "Titoli puliti nei momenti chiave, nel nostro stile oro e blu notte."),
    ("Audio originale", 30, "9:16", "Mantieni il suono originale, musica bassa o assente."),
    ("Tempi e transizioni", 30, "9:16", "Transizioni coerenti (tagli netti o dissolvenze), ritmo regolare."),
    ("Colore e luce", 30, "9:16", "Uniforma i colori di tutte le clip con un look naturale e luminoso."),
    ("File sorgente e dispositivi", 30, "9:16", "Unisci clip da telefoni diversi uniformando formato, luce e audio."),
]
cat("editing", "Operazioni di editing e formati", "Editing operations & formats",
    ["Generale"], EDITING, nota="Il sito elenca 22 gruppi di operazioni; qui un prompt di partenza per ciascuno.")


def main():
    data = {"fonte": "Classificazione ripresa da shortyedit.com/use-cases (dicembre 2026); testi scritti da Studio AB.",
            "categorie": CATS}
    json.dump(data, open(os.path.join(ROOT, "tools", "prompt_library.json"), "w"), ensure_ascii=False, indent=1)
    js = ("// Libreria dei prompt di montaggio (generata da tools/prompt_library.py: modifica lì, non qui).\n"
          f"export const PROMPT_LIBRARY = {json.dumps(CATS, ensure_ascii=False)};\n")
    open(os.path.join(ROOT, "app", "src", "prompts.js"), "w").write(js)
    n = sum(len(c["brief"]) for c in CATS)
    combos = sum(len(c["brief"]) * max(1, len(c["sottocategorie"])) for c in CATS)
    print(f"{len(CATS)} categorie, {n} prompt, {combos} combinazioni con le sottocategorie")


if __name__ == "__main__":
    main()
