import re
import unicodedata


def normalize(text):
    text = text.casefold()
    text = text.replace("æ", "ae").replace("ø", "oe").replace("å", "aa")
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = re.sub(r"[^\w]+", " ", text)
    return " ".join(text.split())


def category_key(category):
    key = normalize(category)

    if "kreds" in key and "danse" in key:
        return "kreds og faellesdanse"
    if "marsch" in key or "march" in key or "ganglaat" in key:
        return "marsch og gaanglaat"
    if "soenderhoning" in key or "fanniker" in key:
        return "soenderhoning mandoddanser og fanniker"
    if "schottish" in key or "reinlaender" in key:
        return "schottish norsk reinlaender"
    if "turdanse" in key:
        return "turdanse o lign"
    if "polska" in key or key == "pols":
        return "polska pols"
    if "andre melodier" in key:
        return "andre melodier"

    return key


DEFAULT_METERS = {
    "engelsk": "2/4",
    "soenderhoning mandoddanser og fanniker": "2/4",
    "hambo": "3/4",
    "hopsa": "2/4",
    "menuet": "2/4",
    "mazurka": "2/4",
    "polka": "2/4",
    "polska pols": "3/4",
    "tango": None,
    "trekanter": "6/8",
    "turdanse o lign": "2/4",
    "vals": "3/4",
    "andre melodier": None,
    "kreds og faellesdanse": None,
    "marsch og gaanglaat": None,
    "reel": None,
    "schottish norsk reinlaender": None,
}


TITLE_RULES = {}


def add_rules(category, meter, titles):
    """Registriert titelbezogene Taktart-Ausnahmen."""
    cat = category_key(category)
    entries = TITLE_RULES.setdefault(cat, [])

    for title in titles.split(";"):
        title_norm = normalize(title.strip())
        if title_norm:
            entries.append((title_norm, meter))


# Engelsk: Standard 2/4, Ausnahmen 4/4
add_rules("Engelsk", "4/4", """
Brännvinsdans;
Danish Tune;
Vinterengelsker;
Engeliska;
Lille Serenade;
Lyø Engelsk;
Optimisternes Engelsker;
Brudmarsch från Lillhärdal;
Tema av Pelle Björnlert;
To pars engelsk;
Træfferen
""")


# Sønderhoning, Mandødanser og Fanniker:
# Standard 2/4, Ausnahmen 3/4 und 6/8
add_rules("Sønderhoning, Mandødanser og Fanniker", "3/4", """
Æ Beeshus;
December Styk;
Der bor en bager;
Rask sønderhoning;
En pige vandred' ud i en have;
Hej vil du med så kom, så gør vi ryding om;
Jeg så i øster;
Æblet i lommen;
Kære moder, fannik;
Kirsten og jeg;
Rasksønderhoning;
Kirstine gik tit i lunden ene;
Mellem fire og fem;
Poul Pejsen;
Oh de kvindfolk
""")

add_rules("Sønderhoning, Mandødanser og Fanniker", "6/8", """
Æ Lam;
Sydvest (Brudemarch)
""")


# Hopsa: Standard 2/4, Ausnahmen 4/4
add_rules("Hopsa", "4/4", """
Galopkringle;
Tevand;
Hopsa i H-moll
""")


# Kreds- og Faellesdanse
add_rules("Kreds- og Faellesdanse", "6/8", """
6 Thur e. Rasmus Christoffersen;
Alsinger sekstur;
Anton Kusks Sextur;
Brandelev, Sekstur fra;
Den muntre Kreds, Vommevad;
Du har så kønne øjne;
Du har så ømt et øje, i G-dur;
Familie sekstur fra Præstø;
Familiedans;
Frederik Olsens Sekstur;
I-da-bleska, Steen Jagd;
Kristian Marius Nielsen, Sekstur e.;
Ny Sekstur;
Sex Tour Nr. 63;
Sex Tour Nr. 78;
Sorø, Sekstur fra
""")

add_rules("Kreds- og Faellesdanse", "3/4", """
Alsinger sextur - Valse sekstur, Stolbro;
Jødetur fra Mors;
Långdans från Sollerön;
Långsomma Gjârted;
Sekstur på langs;
Sisken;
Svängrumpa;
Uti gröna lunden, dur;
Uti gröna lunden, mol;
Var det du eller var det jag;
Varsoviane
""")

add_rules("Kreds- og Faellesdanse", "2/4", """
Bøhmerdans;
Den røde lue, Himmerland;
Den røde lue, Himmerland (FHS version);
Den Røde Lue, Salling;
Doudlebska, Dubleska;
Enkemands Dans fra Læsø;
Fandango;
Feder Mikkel;
Flyv og skub kontra;
Gamle nr. 12;
Hamborg sekstur;
Hamborger paa langs;
Jomfru Lise;
Københavner sekstur fra Thy;
Kysdans eller kyssedansen;
Mellem Kagel og æ Væg;
muntre kreds, Den;
Pigernes Fornöielse e. Christian Tobiassen;
Pigernes Fornøjelse fra Præstø;
Polka sekstur;
Polsk kysdans;
Sekstur fra Præstø II;
Totur fra Vejle
""")

add_rules("Kreds- og Faellesdanse", "3/8", """
Væverdansen;
Zetnia
""")

add_rules("Kreds- og Faellesdanse", "4/4", """
Christians cykel;
Den glade Kobbersmed;
Svebsk;
Yugo
""")


# Marsch og Gånglåt
add_rules("Marsch og Gånglåt", "4/4", """
40 års Marchen;
Delsbo Brudmarsch;
Andakten av Eric Sahlström;
Åreskutan;
Brudmarsch från Stöde e. Larshöga Jonke;
Brudmarsch till Olle och Birgitta;
Bruremarsj fra Valsøyfjord;
Der kom en låt;
Drengenes Marsch;
Elin Frids gånglåt;
Fred Picknell´s Marsch;
Frihetsmarschen;
Gånglåt efter Haga Olle;
Gånglåt efter Troskari Erik;
Ganglåt til kaffe og kager;
Gangstykke fra Mårum;
Gatans parlament;
Gotlands Bröllopsmarsch;
High City Brudemarch;
Iris;
Jämtland, Brudmarsch från;
Jämtlands Brudmarch;
Janet Vahl, Brudemarsch af;
Jens Skjødes March;
Kers Lars Brudmarsch;
Klövsjö Brudmarsch;
Kyrklåt;
Kyrkmarsch från Myra;
Lars Pängs marsch;
Lästringe gånglåt;
Leksands Brudmarsch;
Lindgrens Tivoli;
March fra Fyn I;
March fra Fyn II;
March fra Napoleonstiden;
March fra Rends;
March fra Vestegnen I;
March fra Vestegnen II;
March til Havnens Spillemænd;
Marsch til Skånska Spelfolket;
Mellem fire og fem;
Mungalåten;
Murar Jans marsch;
Norsk brudemarch;
Nr. 13, Marsch;
Parade-March;
Ridmarsch, Gästrikland;
Säckpipemarschen;
skæve marsch, Den;
Skullbräddleken;
Spel Olles Gånglåt;
Strynø Brudemarsch;
Titanolåten;
Trettondedagsmarschen;
Trollens brudmarsch;
Unsetholmen Gånglåt
""")

add_rules("Marsch og Gånglåt", "2/4", """
Bagarns gånglåt;
Barkbrödslåten;
Begåvningsmarsch från Funäsdalen;
Bingsjö, Gånglåt fr.;
Brudlåt från Öje Kapell;
Brudmarsch från Lillhärdal;
Brudmarsch från Stöde e. Larshöga Jonke;
Brudmarsch från Väddö;
Bytt Lasses Brudmarsch;
Dalajärna, Skänklåt från;
Efterkälken;
Fars gånglåt;
Gånglåt e. Mattias Blom, Helsingland;
Gånglåt e. Skommarfar, Skommarfars schottis;
Gånglåt från Äppelbo;
Gånglåt från Orsa;
Gånglåt från Torsåker;
Gärdebylåten;
Hannes Gånglåt;
Helges Signing;
Högdal, Gånglåt från Högtidslåt;
Højby kyrkogårdslåt;
Kronprinsens march;
Kronprinsens March e. Brd. Bast;
Kvarnmyr Lars, March e.;
Kyrkmarsch fr. Östervåla;
Lagmansboda Brudmarsch;
Laske härads brudmarsch;
Lasses Hans Eriksson, skänklåt eft.;
Lejsme Pers brudmarsch;
Leksands Skänklåt;
Lindhs brudmarsch;
Malmlastarens Kvinna;
March e. Levy Wilsen, Læsø;
March fra Fredericia;
March med Vals;
Marsch e. Slunk Hans;
Marsch i säng;
Marsch til Danmarks Spillemænd, Sven Nyhus;
Min Alva;
Min levnads afton;
Mockfjärd, Gånglåt från;
Myndighetsmarsch;
Ölänningen;
Per och Anna, Brudmarsch till;
Promenadestykke;
Rättvikarnas Gånglåt;
Rättviks Brudmarsch;
Rönnåkra Gånglåt;
Rönnqvists brudmarsch från Jämtland;
Roskilde Spillemandsmarch;
Røros, Brudemarsch fra;
Säbb Jons Gånglåt;
Sarkofagmarschen e. Blank Kalle;
Selsø, gånglåt fra;
Skänklåt e. Pekkos Per;
Skänklåt fr. Hedemora;
Skänklåt till Spelman;
Skojaren;
Solmarsch;
Solskenlåten och Kullerullvisan;
Stockholmslåten;
Tarm, Gangstykke fra;
Till Far;
Vägen till Dalstuga
""")

add_rules("Marsch og Gånglåt", "6/8", """
Bryllupsmarch I fra Himmerland;
Bryllupsmarch II fra Himmerland;
Højby skyttemarsch;
March I fra Salling;
March II fra Salling
""")

add_rules("Marsch og Gånglåt", "2/2", """
Jægermarch fra Roskilde
""")


# Menuet, Mazurka und Polka: Standard 2/4, Ausnahmen 4/4
for category in ("Menuet", "Mazurka", "Polka"):
    add_rules(category, "4/4", """
Fölungen;
Fynbo i F;
Pariserpolka;
Snoa från Rätan;
Svenske Nils Hamborger;
Ungerska Järnvägens polkett, Den;
Valdemars 70 års polka
""")


# Polska, Pols: Standard 3/4
add_rules("Polska, Pols", "2/4", """
Aben hedder Jacko, Engels Pols no. 24;
Engelsk Pols dans No 42;
I Havhingstens spåner, Engelsk Pols no 42;
Polskdans;
Schlaraffenland, Polsk no 344
""")

add_rules("Polska, Pols", "5/8", """
Femspring
""")

add_rules("Polska, Pols", "8/8", """
Finnskog pols;
Finnskogs storpolsen;
Puken spelte Da Grue-Kjerka brann;
Sjö-råets polska;
Spaken, polska e, Finnskog Pols e. Olof Svensson
""")

add_rules("Polska, Pols", "9/8", """
Glade Hjerte;
Poppel
""")


# Reel
add_rules("Reel", "2/4", """
Avet Reel;
Christiansøreel;
Donkey reel;
Gl. dansk reel;
Reel Sherbrooke;
Virginia Reel
""")

add_rules("Reel", "4/4", """
Boston Reel;
Donegal Reel;
Reel Béatrice;
Silver bells
""")

add_rules("Reel", "9/8", """
Nine Pins Reel
""")


# Schottish, Norsk Reinlænder
add_rules("Schottish, Norsk Reinlænder", "2/4", """
2-RivisJenkka;
3. maj schottis;
AB ABBA, Scottish;
Anders Frederik Andresson, Schottis e.;
Annegrethes Schottish;
Avenyschottish;
Axel Sjölander, Schottis e.;
Barsebäck I, Rheinlender e. Per Munkberg;
Båtskärsnäs, Schottis fr.;
Bingsjö Schottis;
Bingsjö, Schottis fr.;
Blomqvistarnas Schottis;
D-Molli sotiisi af Konsta Jylhä;
Dammsugare efter Bodil;
Den lille rå;
Dwight Lamb Schottish;
Emil Christiansson, Reinländer e.;
En Strejkende General;
farmoder, Reinlender e.;
Fars Schottish;
Färsk Schottish;
Filuren;
Forlovelsesreinlendar;
Frans-Gerda kroken;
Galopink;
Glommersträsk, Schottis fr.;
Griffenfelt reinlender;
Gumboda, Schottis;
Hamborger Schots;
Hardys lille søde;
Harrin Jenkka, Finsk schottis;
Haverö, Schottis fr.;
Hej Katariina;
Hen til Kommoden;
Hjem fra Ransäter;
Holingen;
Hoptot;
Højby, Skottish fra;
Huu! Schottish;
I Sista Rycket;
Idre 2, Schottis fr.;
Idre 3, Schottis fr.;
Ikke hurtig rejlænder e. Hartvig Mortensen;
Isä-Jussin sottiisi;
Ivan´s Schottish (2);
Ja, dä gör vi;
Jämtland, Schottis fr.;
Jänkä-Joonaksen Jenkka;
Johan på loftet;
Johans Scottish;
Jord i hovedet;
Kall, Schottis fr.;
Kamille skottish;
Klode schottish;
Kom til mig om natten;
Konvulsionlåt;
Kræn Bysteds;
Kristians Schottish;
Långt ner i Småland;
Lanna-Villes schottis;
Lille Sofies skottis;
Livet i Baklia;
Lottis Schottis;
Luring 2;
Lybeckare;
Lyø scottish;
Lyø, Schottish nr 1;
Maalarin Franssin sotiisi;
Magnus Törnblad, Reiländer av;
Malung, Reinleder fr.;
Mangskogen, rejländer från;
Med lette Trin Reinlænder;
Midsommerschottish;
Min tös;
Miss Sophie;
Neådalingen, Reinlender e. Trygve Ørsal;
Norrbotten schottis;
Norsk Export, Olle Moraeus;
Norsk Schottis, Spillet efter Ringnesen;
Norsk scottish, Ringnesen;
Olivia's Schottishe;
Oskar, Rejländer e.;
Pater Katt;
Penttilän sillalla;
Pigernes Fornøjelse fra Læsø;
Pileknäckaren;
Rädda Kalixälven;
Rantavaara-Jussan Sotteesi;
Reine-lænder;
Reinleder fr. Røros, eller Norsk Reinlender;
Reinlender efter Thorvald Trongård;
Reinlender fra Feragen;
Reinlender fra Härjedalen;
Reinlender fra Oppdalsbygda;
Rejlænder e. Madvig Vilsen;
Rejlænder fra Litauen;
Rejlænder nr 54 e. Madvig Vilsen;
Rendalsreinlender;
Ringlender etter Smed-Anders;
Rödön, Schottis från;
Röjås Erik Andersson, Schottis e.;
Røros, Scottish fr.;
Rørostraktene, Reinlendar fr.;
Røysheims gamla;
Russisk Schottis;
Schottis e. Bengt Håkansson i Jät;
Schottis e. Rättviks Spelmanslag eller Schottis från Boda;
Schottis efter Bror Dahlgren;
Schottis från Ljusnarsberg;
Schottis från Luleå;
Schottis från Rättvik;
Schottish i D-dur og D-mol, Schottish fra Vanløse;
Scottish efter Emil Carstedt;
Serpentiner och Konfetti av Mats Edén;
Silivolan sotiisi;
Skållmånsarn;
Skipper schottis, Skepparschottis;
Solschottis;
Stævne-schottish;
Storstugguleken;
strejkende general, den;
Sukkertøj;
Suldrup, Schottish;
Sulhusgubbens Reinlender;
Sulhusgubbens reinlender (FHS 3 repriser);
Svenske Niels, Schottish af;
Syrsornas Dans;
Tant Bolla;
Tæt Trafik;
Thores schottis;
Til Danmark;
Timas Hans Hansson, Schottis e.;
Tivoli schottish;
Tôla dig Janne, Tåla dig Janne;
Tomas Hårds Schottis;
Triol-scottish;
Trollungarnas Schottish;
Ur-schottis;
Vejen til Ransäter, Vägen till Ransäter;
Vihtorin Jenkka;
Winblad;
Yrsnö schottish
""")

add_rules("Schottish, Norsk Reinlænder", "4/4", """
1. juni schottish;
40 somre;
Åhkerschottis;
Ålidhems Höjder;
Ane Louises Skottis;
Ånonschottis;
Barsebäck II;
Bjällran;
Björnes schottis;
Blinde Jannes Schottish;
Böl Olles Schottis;
Bondbröllopsschottis;
Bremsen;
Bro, Schottis fr.;
Dametasken;
Den Gode Maler schottisch;
Der er så langt mellem snapsene;
Dovendyret;
Edholms Schottis;
En Rundrejse Schottish;
En, to og tri;
Erlandstorp;
Esse-schottis, från msterbotten;
Falderebet;
Farfars scottish;
Fødselsdagsschottish til Lars;
Fredrik Kvist;
Fula Schottish;
Gladan;
Gunnar Gladstads Reinlendar;
Hålidia;
Hans Anderssons Reinlender;
Hästschottis;
Heidis Vildmarksschottish;
Hello everybody;
Hilberts scottish;
Hogstadschottis;
Huldrehalling;
Huldrekungens dotterdotter, Wille Grindsäter;
Hurlumhej;
I Østerled;
I Spelmansstugan;
I Wermland;
Idre nr. 4, scottish;
Imeland-Grimeland;
Ivan´s Schottish (1);
Jagtschottish;
Johan på snippen variant;
Johan på Tuva;
Jubilæums Skottish;
Judiths schottish;
Kære Abelone (Så går vi til præsten) Tisse potpourri;
Kellarin Kautta, Ned i källaren;
Kirstens schottish af Thomas Thomsen;
Knaft-Jonkes-Schottis;
Knuds schottish, Frykdalsdans 1 eller Pile-Britas sch.;
Knut Hellbergs schottish;
Københavneren;
Kvaernengs reinlender, Schottish e. Sven Nyhus;
Kyrkschottis;
Labyrinten;
Lille Malenes Skottis;
Lima, schottis från, Reinländer från Transtrand;
Luffarschottis;
Luringen;
Maj scottish;
Mariannes Reinlender;
Martins Skottis;
Melchiors Rejlænder;
Mot lysere tider;
Niels Larsen;
Ninas første schottish;
Norrbottenschottis;
Norsk Reinlender;
Oldermandens Schottish;
På Livets Vej;
Pienet Veitikat;
Pindsvineskindet, e. Lilian og Gitte Vammen;
Pindsvineskindet, skottish;
Pligg-Nisses schottis;
Polskeschottis;
Porjus, Schottis fr.;
Premiewhist;
RavnaRock schottish;
Ravne-skottish;
Rebild Schottisch;
Reinlender af Lars Skjervheim;
Reinlender etter Hermann Liahagen;
Reinlender etter Olav Sataslåtten;
Reinlender i moll og dur;
Reinlender No.3, Reinlender etter Jørgen Tamnes;
Rejlænder (1);
Renglender fra Bjørgen;
Ringlender etter Annar Sundt;
Ringlender etter Post-Anders;
Ringlender fra Engerdal;
Ringlenderen Emil;
Ronnie's scottish;
Rosenstjälken;
Rosor röda som eld;
Säckpipslåten;
Schottis e. Plog Anders Hansson;
Schottis e. Wikman;
Schottis efter Emil Carstedt, Blötmyren;
Schottis efter Harald Danielsson;
Schottis fra Delsbo, e. Meijer brødrene;
Schottis från Blyberg;
Schottis från Enviken;
Schottis från Gjövik;
Schottish e.brødrene Tinus;
Schottish i C;
Sjutti schottis;
Ska du på Nordlek?;
Skøjteløberdans;
Slangen;
Smedens 2. scottish;
Snigelschottis;
Sotare Kjällman;
Spelglädje;
Spelmansschottis av Carl-Erik Berndt;
Staffans minne;
Stockholm, Schottis från;
Stulen schottis;
Stures Schottis, Istukaa;
Svartsynsschottis;
Svens Schottis;
Svenskeren;
Swing-Schottish;
Syltetøj;
Thomas' scottish;
Tok Anders, Klockar Andersson schottis;
Tvillinge Scottish;
Tyrolen, Schottis i;
Vagnshus schottis;
Vrålkåda
""")

add_rules("Schottish, Norsk Reinlænder", "2/2", """
Lindome, Schottis fr.;
Svensk Schottisch I;
Svensk Schottisch II;
The Ping Syndrome, Jens Ulvsand;
Vagns scottish
""")


# Tango
add_rules("Tango", "4/8", """
A Media Luz
""")

add_rules("Tango", "4/4", """
Adios Muchachos;
Adios Muchachos (i G dur);
Det var på Capri
""")


# Trekanter: Standard 6/8
add_rules("Trekanter", "3/4", """
Det jawwer ett enno;
Hurtig trekant;
Trekant III fra Grønbjerg;
Trekant med Vals;
Trekantet Svejtrit
""")

add_rules("Trekanter", "2/4", """
Kydholm Dans;
nr. 6, Trekant;
Nu Går det Løs Birgitte;
Peder Pøhl, Trekant;
Rap dig lidt fra Fur;
Rask med benet fra Fur;
Trekant III
""")

add_rules("Trekanter", "3/8", """
Trekanter fra Syd og Midtjylland;
Tretur med Sving
""")


# Turdanse o.lign.: Standard 2/4
add_rules("Turdanse o.lign.", "2/2", """
Bro bro brille;
Pigernes Tre-ting
""")

add_rules("Turdanse o.lign.", "2/8", """
Amagerdans, Amager-Dands nr 184
""")

add_rules("Turdanse o.lign.", "3/4", """
Bette Mand i Knibe;
Bette Mand ud aa æ Horhied;
Bitte Mand i Knibe;
De Stille Ture - Fire-tur;
De Stille Ture - To-Tur;
De stille ture - Totur, Tretur og Firetur i Vals;
De Stille Ture - Tre-tur;
Den Lange Firtur, Han Herred;
Den lange Firtur, Vejlevesteregn;
Den runde sekstur;
Engelsk Firtur;
Firetur på langs;
Flyvgal e. Peder Spillemand;
Flyvgal fra Himmerland;
Flyvgal fra Randers;
Flyvgal fra Salling;
Gamle Familievals;
Gammel Familievals;
Gedebukkedans;
Gl. Buus' sekstur;
Hammerschmiedsgesellen;
Hele Familien;
Jens Madsens Livsstykke (Jens Lyvsens Madstøk);
Jødetur fra Thy;
Jydsk på næsen (nr 603);
Jydsk paa Næsen (nr 20);
Kalkmandens Vals;
Klapvals fra Vejle;
Kostedans II;
Kræn Skippers Firetur;
Lars Frøstrups valse 6-Tur;
Lars Kusks firetur;
Lille Østerbo;
Matrosdans;
Morten Larsen;
Møllerens Firtur;
Mølleturen (der zweite);
Norsk Fjeldmarch;
Norsk Fjeldmarsch;
Oldemors Firtur;
Otte-tur, Ulfborg;
Ottemandsdans fra Hardsyssel;
Ottetur fra Hadsund;
Ottetur fra Randersegnen;
Ottetur fra Tim;
Østerbo firetur e. Karl Skaarup;
Østerbo Firetur e. Viggo Gade;
Per Jensens Vals (514);
Polonæse;
Sextur på langs;
Skjørpinge firetur;
Skrup´ Lisbeth, Vejle Vesteregn;
Spansk Vals;
Stegt Ål og Honningbrød;
Stille Firtur i vals;
Stille Totur;
Stille Tretur i vals;
Svensk Mazurka;
Svensk Vals;
To Ting fra Vestegnen;
To Ting fra Fur;
Trenderup;
Trip´ Mett´;
Trompeter Christrups Vals;
Vals fra Lolland-Falster;
Vals Sekstur;
Vals-Totur
""")

add_rules("Turdanse o.lign.", "3/8", """
Det blå Flag, Sønderjylland;
Dobbelt Kæde;
Engelsk Firetur;
Femtur fra Halsnæs;
Firkantet laadne, Den;
Firtur e. Niels de Fries nr.1;
Firtur e. Niels de Fries nr.2;
Firtur med Sving;
Galopin;
Hamborger Kontra;
Jødetur;
Jødetur fra Falster;
Jødetur fra Halsnæs;
Jødetur fra Præstø;
Jødetur på Raas;
Kaperollika;
Kjærlighed forudan Strømper;
Kontra fra Blegind;
Kontrasejre fra Langeland;
Lette Hans;
Ottetur fra Tåsinge;
Pærevals;
Peder Skyt;
Perpendiken;
Russisk kontra eller Gammel Ottemandsdans;
Sekstur fra Nordfyn;
Sekstur med Vals fra Tåsinge;
Sextuur (nr 16 fra Gievninge);
Springfort;
Svejtrit efter A. Graversen;
Totur fra Tåsinge
""")

add_rules("Turdanse o.lign.", "4/4", """
Cumberland Square Eight;
Enkevals;
Fatter og Mutter gaar til Marked;
Halvfemtetur fra Præstø;
Halvfemtetur fra Thy;
Halvfemteturen e. Viggo Gade;
Holmstrup firtur;
Kontramarsch;
lille Vendelbo, Den;
Mølleturen (der erste);
Raw-Jyde Vals;
Reel nr 206;
Skøjteløberdans
""")

add_rules("Turdanse o.lign.", "4/8", """
Ridder Kvadrillen
""")

add_rules("Turdanse o.lign.", "6/8", """
6 Tur fra Karise;
Blå Jig;
Børsmose ottetur;
Damernes Fornøjelse;
Den gamle Sekstur;
Den gamle Sex;
Den store Hamborger;
Den Toppede Høne fra Vendsyssel;
Engelsk Dans fra Bornholm;
Familie-Tretur;
Fandango;
Firkantet Reel;
Firtur fra Kalvehave;
Firtur fra Sejrø;
Forgangen Nat;
Francaise Imperiale;
Galoping;
Gammel Sekstur;
Gammel Sekstur med fire par;
Gue venner;
Halvtredietur;
Halvtredjetur;
Hemmelig Sekstur;
Hoftur fra Møn;
Karens Sextur;
Kollemorten;
Kontra fra Svinninge;
lange sekstur, den;
Lapetöse;
Les Lanciers (Hart);
Les Lanciers (Mikel);
Molbo-Sextur;
Munter Tretur;
Nøddebo sekstur;
Ottemandsdans;
På Vejen Hjem;
Pærs Vals;
Polsk Sekstur;
Ridderen af Randers Bro;
Sekstur #104;
Sekstur #187b;
Sekstur #229;
Sekstur #248;
Sekstur af Sophus Ellekjær;
Sekstur fra Fur;
Sekstur fra Læsø fra 358;
Sekstur fra Læsø fra Roskilde;
Sekstur fra Møn;
Sekstur fra Slagelse;
Sekstur fra Stadil;
Sekstur I;
Sekstur ll fra Vendsyssel;
Sekstur på række;
Sekstur til Odsherreds Folkedanserforenings 10 års Jubilæum;
Sex Tur no. 17;
Sextour;
Sextur fra Jerslev Sj;
Simpel Sekstur;
Svejtrit;
Svendborg Sekstur;
Syvtur fra Sønderjylland;
Totrin, Jens Holms nodebog;
Totur i svejtrit;
Tre gange seks;
Tre Tuur - Gievninge;
Trekant;
Trekantet Sløjfe;
Tretur i svejtrit;
Vester-Herreds Sekstur
""")


# Vals: Standard 3/4
add_rules("Vals", "2/4", """
Romerske Vals, Den
""")

add_rules("Vals", "3/8", """
Agerkrog nr. 36, Vals fra;
Agerkrog nr. 51a og 54, Vals fra;
To valse fra Agerkrog;
Vals fra Hillerød;
Vals fra Vestegnen II;
Vals-Firetur
""")

add_rules("Vals", "6/8", """
Oktoberregn;
Reventlow nr. 145
""")


# Andre Melodier
add_rules("Andre Melodier", "2/2", """
Mi´ Swotbroged Ko
""")

add_rules("Andre Melodier", "2/4", """
At samles - skilles ad;
Axel och Ida;
Bette Mett´, e. Svend Madsbøll;
Bogbinderdansen;
Boura;
Dans fra Thurø, Dands fra Turø;
Dansk Morgenstjerne;
Farfar Westmans snoa;
Fastelavn;
Fire strømper uden fod;
Frans Riil fra Fur;
Fransk morgenstjerne;
Frantz Galop - julegalop;
Frk. Jørgensens rigadon;
Fyr Anders stjuls;
Go Jawten;
Halling e. P.A.Olsen Stensland;
Halling efter Martin Martinsson;
Halling etter Thorvald Tronsgård;
Halling från Ekshärad efter Per Lööf;
Hamborger svejtrit;
Helmisbruden fra Fur;
Hornfiffen;
Hulkenlåten;
Jämt schå - Snoa;
Jeg gik mig over sø og land;
Klap-finale;
Klapdans;
Kragetræet;
Langskibet;
Lars Frøstrups Riil;
Lätt å Lagom;
Lill-kalven;
Lygtemanden;
Myhrhalling;
Näsvisa från Älvdalen;
Noas Snoa;
Nu har vi altså jul igen;
Nu har vi atter jul igen i F-dur;
Old french;
Ost å brö;
Rebslagerdans;
Russeren, e. Svend Madsbøll;
Så vender vi æ røv til æ dør;
Singsalia;
Små grodorna;
Solskenssnoa;
Søren Banjomus;
Spelmannen;
Springforkert;
Stjuls;
Stolt Signild;
Stop galop;
Svensk maskerade;
Svensk Maskerade eller 3 ting fra Fur;
Syvspring fra Fur;
Syvtrit;
Tsiffsa, snoa;
Zorros mærke
""")

add_rules("Andre Melodier", "3/4", """
Bonden og Ræven;
Det kimer nu til julefest;
Glade Jul;
Hej, du søde juletid;
Jydsk Polonæse;
Midsommervise;
Musik over Præstø Fjord;
Opp å ud å å;
Rimppa;
Sikken voldsom trængsel og alarm;
Snurrebocken;
To Ting;
Ungkals dans;
Unser alte Kath;
Vejrmølledans;
Venjan, Visa från;
Visen om de tre musikanter
""")

add_rules("Andre Melodier", "4/4", """
ABC-visen;
Angels from the realms of glory;
Bee's Wing, The;
Bjældeklang;
Bochmir;
Chief O'Neill's Favourite;
Da Slockit light af Tom Anderson;
Dans nr. 10 og Proportion nr. 11;
Dans nr. 22 og Proportion nr. 23;
Dans nr. 6 og Proportion nr. 7;
December sang;
Deck the halls;
Dejlig er den himmel blå;
Dejlig er jorden;
Den himmelblå;
Det jul det´ cool;
Fäbod Psalm, Gammal;
Finsk humpa eller Heili Karjalasta Humppa;
Fishers Hornpipe;
Fransk Morgenstjerne (nr. 16);
Galop de Montmanier;
Gigue du Diamant bleu;
Good King Venceslas;
Himmelsengen;
Himmelsengen - The crooked stove Pipe;
Hojda Hojda e. Jaceks;
Hommage á Edmond Pariso;
Højt fra træets grønne top;
Hur var du i aftes så sildig (nr. 37);
Idas vaggvisa;
Jeg så en ulv en ræv en hare;
Jeg så julemanden kysse mor;
Julebal i nisseland;
Julen sig nærmer;
Juletræet med sin pynt;
Katarinas humppa;
Kender du den om Rudolf;
Liberty;
Morbror Werners snoa;
Murchy (nr. 14);
På loftet sidder nissen med sin julegrød;
Rap Jul;
Return from Helsinki;
Risengrødsang;
Rudolf rullemand fra Fyn;
Salty Dog Rag;
Salty Dog Rag i G;
Senja;
Sidsel Viddelvand;
Skal vi klippe vore julehjerter sammen;
Sofie Amalie kontra;
Træfsang;
Trojka;
Velkommen igen Guds engle små;
Vest-for-brændingen;
Willafjord
""")

add_rules("Andre Melodier", "6/8", """
Da Shaalds o' Foula;
Der er noget i luften;
Francaise 1. tur;
Frederiks kontra;
Hamborg zweitrit;
Julen har bragt velsignet bud;
Set canadien de Quebec;
Svøbsk;
The three sea captains;
Totrin
""")

add_rules("Andre Melodier", "9/8", """
Garech´s Wedding
""")

add_rules("Andre Melodier", "UNREGELMÆSSIG", """
En rose så jeg skyde
""")


def get_target_meter(category, title):
    """Titel-Ausnahme hat Vorrang vor dem Kategorie-Standard."""
    cat = category_key(category)
    title_norm = normalize(title)

    candidates = sorted(
        TITLE_RULES.get(cat, []),
        key=lambda item: len(item[0]),
        reverse=True,
    )

    for rule_title, meter in candidates:
        if title_norm == rule_title:
            return meter

        if len(rule_title) >= 10 and (
            rule_title in title_norm or title_norm in rule_title
        ):
            return meter

    return DEFAULT_METERS.get(cat)
