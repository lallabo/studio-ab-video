# Studio AB Video – Guida di installazione e uso (versione 1.3.2)

> **Novità della 1.3 – video più realistici**
> - Ogni clip AI viene **rifinito**: fotogrammi intermedi calcolati con RIFE (movimento fluido senza i bordi che "colano"), dettagli ricostruiti con Real-ESRGAN (il video non è più un ingrandimento sfocato), nitidezza moderata e grana pellicola finissima (niente effetto "plastica").
> - **Qualità del modello video** regolabile: Veloce, **Alta** (consigliata, predefinita) e Massima, in **Motore → Kaggle**.
> - Testi per il modello video riscritti per il fotorealismo (luce, materiali, ottica, geometrie ferme).
> - **Avatar che parla** senza l'effetto "moviola": il gesto non va più avanti e indietro, ogni clip parte e torna sulla tua foto; oltre 10 secondi di voce usa due clip diversi.
> - **Modelli di prompt**: 270 esempi pronti nel Montaggio AI, divisi per esigenza come su Shorty.
> - **1.3.2 – Formati e durata**: scegli tra **1920×1080 orizzontale**, **1080×1920 verticale**, **1440×1080 (4:3)** e **1080×1080 quadrato**, tutti in alta definizione; per Avatar nella scena, Render → video, Tour, Prima/dopo e Timelapse scegli la **durata: 5, 10, 15, 20, 25 o 30 secondi**.
> - **1.3.1 – Full HD vero**: il formato predefinito è **1920×1080** (16:9) e i clip AI escono già a 1920×1080 con dettaglio reale, non ingranditi. Gli altri formati (Reel 9:16, quadrato…) restano selezionabili e anche loro escono alla risoluzione piena del formato (es. 1080×1920).

App Android (usabile anche dal browser del PC) con tre gruppi di strumenti:
- **Video AI**: video con il tuo avatar e la tua voce clonata, video di cantieri, render e progetti;
- **Montaggio AI** (funzioni tipo Shorty): monta da sola le clip che giri tu, partendo da una descrizione o da un video di riferimento, ed estrae shorts da un video lungo;
- **Voce e audio** (funzioni tipo ElevenLabs): testo→voce, doppiaggio, cambio voce, pulizia audio, trascrizione, effetti sonori e musica.

**È totalmente gratuita**: usa modelli AI open-source che girano sulla GPU gratuita di Kaggle (Google).

| Pezzo | A cosa serve | Costo |
|---|---|---|
| **App Studio AB Video** | Crei i video, gli avatar, guardi e condividi i risultati | Gratis |
| **Motore su Kaggle** | Genera i video con la GPU (circa 30 ore a settimana) | Gratis |
| **Archivio Hugging Face** | Conserva foto, voci e video (privato) | Gratis |
| **ntfy** | Ti avvisa sul telefono quando un video è pronto | Gratis |

Modelli usati, open-source e utilizzabili a fini commerciali:

| Modello | Serve per | Licenza |
|---|---|---|
| Wan 2.2 + Lightning | video da immagini | Apache 2.0 |
| RIFE 4.25 | fluidità dei clip AI | MIT |
| Real-ESRGAN general x4v3 | dettagli dei clip AI | BSD-3 |
| Chatterbox Multilingual (+ VC) | voce clonata in 23 lingue, cambio voce | MIT |
| LatentSync 1.5 | labbra sincronizzate | Apache 2.0 |
| Qwen2.5-VL-7B | guarda le clip, decide il montaggio, traduce | Apache 2.0 |
| faster-whisper | trascrizione e sottotitoli | MIT |
| Demucs | separa la voce dai rumori | MIT |
| ACE-Step 1.5 | musica originale | MIT |
| Stable Audio Open 1.0 | effetti sonori | Stability Community: gratis anche per uso commerciale **sotto 1 milione di USD di fatturato annuo** |
| BiRefNet | scontorno della persona | MIT |

---

## 1. Archivio gratuito (Hugging Face) – 5 minuti

1. Vai su **huggingface.co** e crea un account gratuito, poi conferma l'email.
2. Clicca sulla tua foto in alto a destra e scegli **Settings**, poi **Access Tokens**, poi **Create new token**.
3. Come tipo scegli **Write**. Come nome scrivi `studioab-video`. Clicca **Create token**.
4. Copia il token: inizia con `hf_`. Ti servirà al punto 5.
5. **Solo per gli effetti sonori**: apri huggingface.co/stabilityai/stable-audio-open-1.0, compila il modulo e clicca **Agree** per accettare la licenza. Senza questo passaggio gli effetti sonori vanno in errore, mentre tutto il resto funziona.

## 2. GPU gratuita (Kaggle) – 5 minuti

1. Vai su **kaggle.com** e crea un account gratuito (va bene anche con Google).
2. In **Settings**, sezione **Phone verification**, verifica il numero di telefono. **È obbligatorio**: senza verifica Kaggle non dà né GPU né Internet.
3. Sempre in **Settings**, sezione **API**, clicca **Create New Token**. Ti servono due dati:
   - il **nome utente**;
   - la **chiave**: se Kaggle scarica il file `kaggle.json`, aprilo con un editor di testo e copia il valore di `"key"`; se invece mostra un token che inizia con `KGAT_`, copia quello.

## 3. Notifiche (ntfy) – 2 minuti

1. Installa sul telefono l'app gratuita **ntfy** dal Play Store.
2. Il nome dell'argomento lo trovi nell'app Studio AB Video, scheda **Motore → Notifiche** (punto 5). In ntfy tocca **+**, incolla quel nome e tocca **Iscriviti**.

## 4. Crea il file da installare (APK) con GitHub – 10 minuti, solo la prima volta

È la stessa procedura di App Studio AB.

1. Su **github.com** crea un nuovo repository, ad esempio `studio-ab-video`. Può essere **privato**.
2. Estrai lo zip **Studio-AB-Video.zip** e carica nel repository **tutto il contenuto** della cartella `studio-ab-video`: con **Add file → Upload files** trascini le cartelle `app`, `motore`, `tools`, `.github` e i file `GUIDA.md` e `.gitignore`.
   - La cartella `.github` è nascosta. Se non la vedi o non si carica, usa **Add file → Create new file**, scrivi come nome `.github/workflows/apk.yml` e incolla il contenuto del file `apk.yml` che trovi nello zip.
3. Apri la scheda **Actions**. La compilazione parte da sola (se non parte, scegli **Crea APK Studio AB Video** e poi **Run workflow**) e dura circa 6–10 minuti.
4. Quando ha finito, apri **Releases** sulla destra della pagina del repository. Dal telefono scarica **Studio-AB-Video.apk** e installalo. Android ti chiederà di consentire l'installazione da questa fonte: accetta.

> Dal PC puoi usare l'app anche senza APK: nella cartella `app` esegui `npm install` e poi `npm run dev`. In questo caso il tasto **Avvia motore** può essere bloccato dal browser: usa **Apri su Kaggle** (vedi punto 6, avvio a mano).

## 5. Prima configurazione dell'app

1. Apri l'app e vai nella scheda **Motore**.
2. Incolla il token Hugging Face e tocca **Collega**. L'app crea da sola l'archivio privato `tuonome/studioab-video`.
3. Nella sezione **Kaggle** inserisci il nome utente e la chiave, poi tocca **Salva**.
4. Nella sezione **Notifiche** copia il nome dell'argomento e iscriviti in ntfy (punto 3).
5. Sempre nella sezione **Kaggle**, alla voce **Qualità dei video AI**, lascia **Alta** (consigliata). **Massima** dà più dettagli ma è più lenta; **Veloce** serve solo per le prove. La scelta vale dalla successiva accensione del motore.
6. Nella sezione **Marchio** carica il **logo** (meglio PNG con sfondo trasparente), scegli dove posizionarlo, controlla i contatti del cartello finale e tocca **Salva marchio**.

## 6. Avviare il motore

**Dall'app:** scheda **Motore**, tocca **Avvia motore**. Kaggle impiega 3–10 minuti ad accendersi, poi il pallino diventa verde e arriva la notifica «Motore acceso». Quando metti un video in coda a motore spento, l'app prova ad avviarlo da sola.

- **La prima volta** il motore scarica i modelli: circa 23 GB per il video con qualità Alta (21 GB con Veloce, 25 GB con Massima), più circa 30 MB per la rifinitura, poi la voce e le labbra quando servono. Il primo video richiede quindi **20–40 minuti in più**. I download vengono ripetuti a ogni accensione (Kaggle non conserva nulla tra una sessione e l'altra), ma sono veloci: circa 5–10 minuti.
- Il motore **si spegne da solo** dopo 20 minuti senza lavori (il valore si cambia nelle impostazioni), così non consuma le ore gratuite. Una sessione dura al massimo 12 ore.

**Avvio a mano** (se il tasto non funziona):
1. Su kaggle.com scegli **Create → New Notebook**, poi **File → Import Notebook** e carica `motore/Motore-Studio-AB-Video.ipynb`.
2. Nel pannello a destra imposta **Accelerator = GPU T4 x2** e **Internet = On**.
3. In **Add-ons → Secrets** aggiungi tre segreti: `HF_TOKEN` (il tuo token), `HF_REPO` (per esempio `tuonome/studioab-video`, lo vedi nell'app in **Motore → Archivio**) e `NTFY_TOPIC`.
4. Clicca **Save Version**, poi **Save & Run All (Commit)**. Il motore lavora anche se chiudi la pagina.

## 7. Creare l'avatar (una volta sola)

Scheda **Avatar → + Nuovo**:
- **Foto (1–3)**: nitide, viso frontale ben illuminato, mezzo busto, sfondo semplice e niente occhiali scuri. La prima è quella principale. **Il volto dei video parte da questa foto**, quindi la qualità della foto decide quella del video.
- **Voce**: leggi il testo proposto con calma per 30–60 secondi, in una stanza silenziosa e con il telefono a 20–30 cm.
- **Consenso**: puoi creare avatar solo di te stessa o di persone che ti hanno dato il consenso scritto.

## 8. Video AI: i sei tipi di video

| Tipo | Cosa fa | Tempo stimato* |
|---|---|---|
| **Avatar che parla** | Il tuo avatar legge un testo con la tua voce clonata, oppure un audio che registri tu, con le labbra sincronizzate. Sfondo: la tua foto oppure un render | 25–50 min |
| **Avatar nella scena** | Ti inserisce in un render e ti anima: indichi l'edificio, cammini, accogli | 15–30 min |
| **Render → video** | Movimenti di camera da render o foto: drone, orbita, gru, interni, dal giorno alla sera… | 10–20 min a scena |
| **Tour di progetto** | Più scene con didascalie, titolo iniziale, voce, musica e cartello finale con i contatti | 10–20 min a scena |
| **Prima / dopo** | Tendina dal cantiere al render e/o trasformazione AI | 2 min (tendina) · 20 min (AI) |
| **Timelapse cantiere** | Foto dell'avanzamento in sequenza, con dissolvenze o trasformazione AI | 2 min (classico) · 15 min a passaggio (AI) |

\* Sono stime per la GPU gratuita T4. I tempi reali li misuriamo con i primi video: l'app mostra la media nella scheda Motore.

**Formato** (tutti in alta definizione): **1920×1080 orizzontale** (predefinito), **1080×1920 verticale** per Reel e Storie, **1440×1080 (4:3)**, **1080×1080 quadrato**.

**Durata** (Avatar nella scena, Render → video, Tour, Prima/dopo, Timelapse): tocca **5, 10, 15, 20, 25 o 30 s** alla voce **Durata del video**. È la durata totale, cartelli iniziale e finale compresi. Nel Render → video e nel Tour il tempo viene diviso tra le immagini; le inquadrature lunghe sono fatte di pezzi da 5 secondi che continuano uno dall'altro, senza stacchi. Ogni 5 secondi di video AI richiedono circa 3–5 minuti di motore (stima), quindi un video di 30 secondi richiede circa 20–30 minuti. Per l'**Avatar che parla** la durata la decide il testo: sotto il riquadro vedi «circa N secondi»; per 30 secondi bastano circa 70 parole.

**Montaggio** (per tutti i tipi): quadrato o post 4:5; logo; sottotitoli automatici; cartello iniziale con titolo; cartello finale con i contatti; musica con abbassamento automatico del volume quando parla la voce. Per la musica usa solo brani di cui hai i diritti.

**Consigli per risultati migliori**
- Render ad alta risoluzione, senza scritte (il modello deforma i testi).
- Per prima/dopo e timelapse usa foto **scattate dallo stesso punto**.
- I movimenti lenti (avvicinamento lento, dal giorno alla sera, scena viva) sono i più stabili. Il drone in orbita è il più spettacolare ma deforma di più le architetture complesse.
- Con la scelta della durata non serve più calcolare le scene: puoi fare 30 secondi anche con una sola immagine. Più immagini danno più varietà; oltre i 15 secondi su una sola inquadratura i colori possono cambiare leggermente verso la fine.

## 9. Montaggio AI (funzioni tipo Shorty)

**Montaggio AI**: carichi le clip girate col telefono (cantiere, interni, tu che parli), eventuali foto o render, e descrivi il video che vuoi. Puoi aggiungere un **video di riferimento** di cui ti piacciono ritmo e stile. Il motore:
1. trascrive il parlato e trova i cambi d'inquadratura;
2. guarda ogni inquadratura e le dà un voto di qualità;
3. sceglie e ordina le parti migliori in base alla tua descrizione e al riferimento;
4. toglie pause ed esitazioni («ehm», «uhm»), inquadra in verticale seguendo il volto e applica il look colore;
5. aggiunge sottotitoli dinamici (le parole si accendono in oro mentre parli), il titolo di aggancio, logo, cartelli e musica: dalla libreria, caricata da te o composta apposta.

- **Modelli di prompt**: in alto nel Montaggio AI apri **Modelli di prompt**, scegli **Categoria** (es. Immobiliare – annunci, Soggiorni e location, Esperti e fondatori), **Tipo** e **Video**, poi tocca **Usa questo modello**: descrizione, durata e formato si compilano da soli e puoi modificarli. Sono 270 esempi, divisi come su Shorty; l'elenco completo è anche nel Word «Libreria prompt montaggio Studio AB».
- **Stili predefiniti**: Dinamico, Lusso, Cinematico e Naturale, da usare al posto del video di riferimento.
- **Versioni**: fino a 3 varianti con titoli e aperture diversi, utili per i test A/B delle inserzioni, e lo stesso montaggio esportato in più formati (9:16, 16:9, 1:1, 4:5, 3:4, 4:3, 21:9).
- **Modifica con istruzioni**: dal montaggio finito scrivi cosa cambiare (es. «più veloce, apri con la terrazza») e il motore lo rifà in pochi minuti, senza rianalizzare le clip. Se elimini il montaggio originale, le modifiche non sono più possibili.
- **Musica dal riferimento**: usa la musica del video di riferimento, senza le voci, ma solo se hai i diritti su quel brano.

**Annuncio immobiliare**: inserisci titolo, zona, m², locali, bagni, classe energetica, prezzo e punti di forza, poi carichi foto e clip dell'immobile. Ottieni un reel con il titolo d'apertura e i dati in sovrimpressione che compaiono lungo il video, più cartello finale con i tuoi contatti.

**Togli pause**: per un video in cui parli in camera toglie silenzi ed esitazioni, aggiunge i sottotitoli e, se scegli un altro formato, inquadra seguendo il volto.

**Shorts da video lungo**: da una presentazione, un'intervista o una diretta ricava da 1 a 5 reel verticali con i momenti migliori, ognuno con titolo di aggancio e sottotitoli dinamici.

Le clip si possono scegliere anche da **Google Drive**, direttamente dal selettore file del telefono.

Per i video pesanti (oltre 300–400 MB) il caricamento dal telefono può richiedere qualche minuto: meglio usare il Wi-Fi.

## 10. Voce e audio (funzioni tipo ElevenLabs)

| Strumento | Cosa fa | Ricevi |
|---|---|---|
| **Testo → voce** | Legge un testo con la tua voce clonata o con una voce standard, in 23 lingue, con espressività e ritmo regolabili | MP3 |
| **Doppiaggio** | Traduce un video nella lingua che scegli mantenendo la stessa voce (o quella di un tuo avatar); conserva i suoni di sottofondo; facoltativi sottotitoli e labbra sincronizzate | video + audio + SRT |
| **Cambia voce** | Rifà un audio o un video con un'altra voce registrata, mantenendo intonazione e pause | audio o video |
| **Pulisci audio** | Separa la voce da vento, traffico e rumori di cantiere | voce pulita, fondo separato, video ripulito |
| **Trascrizione** | Testo a paragrafi, sottotitoli SRT/VTT e, se vuoi, un riassunto con i punti chiave | TXT, SRT, VTT |
| **Effetti sonori** | Suoni e ambienti da una descrizione in italiano (es. «pioggia sulla finestra»), anche applicati a un video | 1–3 varianti MP3 |
| **Musica** | Brani originali strumentali o cantati, da 30 secondi a 3 minuti; si salvano nella **libreria musicale** che poi scegli nel montaggio | 1–3 varianti MP3 |

**Voci senza foto**: nella scheda Avatar puoi salvare anche solo una voce, ad esempio quella di un collega che ti ha dato il consenso.

## 11. Limiti, detti chiaramente

- **Qualità**: con la rifinitura della 1.3 i clip sono più fluidi e nitidi (escono alla risoluzione piena del formato, per esempio 1920×1080, invece di 832×480 ingranditi), ma restano un gradino sotto i servizi a pagamento come Veo, Kling o Higgsfield, soprattutto per mani, scritte e geometrie complesse. Nessun video AI è "perfetto" al primo colpo: se una clip non ti convince, rifalla (ogni volta il risultato cambia). Il massimo realismo si ottiene montando **riprese vere** col Montaggio AI e usando l'AI solo per animare render e foto.
- **Avatar che parla**: il volto parte dalla tua foto ed è fedele. La zona della bocca viene ricostruita a risoluzione ridotta (versione leggera di LatentSync, adatta alla GPU gratuita) e può risultare un po' più morbida del resto. Funziona meglio con inquadrature a mezzo busto.
- **Montaggio AI**: capisce bene parlato, qualità e ordine delle clip, ma non è un montatore umano. Se il risultato non ti convince, riscrivi la descrizione in modo più preciso (es. «apri con la facciata, chiudi con me che parlo»).
- **Doppiaggio**: le traduzioni più lunghe dell'originale vengono accelerate fino al 30%. Oltre quel limite il video si allunga leggermente sull'ultima immagine.
- **Primo uso di ogni strumento**: ogni modello si scarica la prima volta che lo usi in una sessione (da 2 a 10 minuti in più).
- **Ore gratuite**: circa 30 ore di GPU a settimana su Kaggle. Il contatore lo vedi su kaggle.com, in **Settings**.
- **Rifinitura**: è stata provata davvero (RIFE e Real-ESRGAN, su processore): funziona. Su Kaggle dovrebbe aggiungere circa 1 minuto per clip (stima, da verificare alla prima prova).
- **Prima esecuzione**: il motore è stato provato senza GPU (montaggio, formati, sottotitoli, prima/dopo, timelapse classico e flusso di tutti i 17 strumenti, con i modelli AI simulati). La parte AI verrà provata la prima volta su Kaggle. Se un video va in errore, l'app mostra il messaggio nella scheda Video: copialo e mandamelo, insieme alle ultime righe del log di Kaggle (**Kaggle → il notebook → Output/Log**).

## 12. Sicurezza e uso responsabile

- I token sono salvati solo sul tuo telefono e, quando avvii il motore dall'app, nel notebook Kaggle, che è **privato**. Se perdi il telefono, revoca i token su Hugging Face e su Kaggle e creane di nuovi.
- **Cambia voce** e **doppiaggio** solo con voci di persone che hanno dato il consenso.
- Ogni audio generato da Chatterbox contiene una **filigrana inudibile** che lo identifica come sintetico. Per correttezza, nei video pubblicati con l'avatar è bene indicare che sono realizzati con l'AI.
- Avatar e voci solo di persone che hanno dato il consenso.

## 13. Aggiornare l'app o il motore

**Dalla 1.2 alla 1.3** sono cambiati: `GUIDA.md`, `motore/` (pipelines.py, media.py, worker.py, setup.sh, Motore-Studio-AB-Video.ipynb, ai/run_wan.py, nuovi ai/run_enhance.py e ai/rife_net.py), `app/src/` (main.js, store.js, kaggle.js, style.css, nuovo prompts.js), `app/public/motore.ipynb` e `tools/`. Il modo più semplice: carica di nuovo tutto il contenuto della cartella `studio-ab-video` con **Add file → Upload files** e conferma la sostituzione.

Se ti mando file aggiornati, caricali nel repository GitHub al posto dei vecchi: GitHub ricrea da solo l'APK nelle Releases. Il notebook del motore è incluso nell'app, quindi con **Avvia motore** parte sempre la versione nuova.
