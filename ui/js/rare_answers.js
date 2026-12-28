// Questions with many right answers, for Curllion in quiet_toys.js. Each has four lines: what nearly everybody says, what many say, what few say, and what hardly anybody thinks of.
// How rare an answer is was judged by hand for this app; it is not a survey. A / joins other ways to write the same answer.
export const POINTS = [10, 35, 70, 100];
const list = `
A country in Europe
france, germany, spain, italy, united kingdom/uk/great britain/britain/england
portugal, greece, netherlands/holland, belgium, switzerland, austria, ireland, poland, sweden, norway, denmark, finland, russia, ukraine
hungary, czechia/czech republic, croatia, iceland, romania, bulgaria, serbia, slovakia, slovenia, luxembourg, malta, cyprus, albania, estonia, latvia, lithuania, monaco, turkey
andorra, liechtenstein, san marino, moldova, north macedonia/macedonia, montenegro, bosnia and herzegovina/bosnia, belarus, kosovo, vatican city/vatican, georgia, armenia, azerbaijan
A country in Africa
egypt, south africa, nigeria, kenya, morocco
ethiopia, ghana, algeria, tunisia, libya, sudan, somalia, uganda, tanzania, zimbabwe, madagascar, senegal, congo/republic of the congo, democratic republic of the congo/dr congo/drc
angola, cameroon, ivory coast/cote divoire, mali, mozambique, namibia, botswana, rwanda, zambia, chad, niger, sierra leone, liberia, south sudan, mauritius
benin, burkina faso, burundi, cape verde/cabo verde, central african republic, comoros, djibouti, equatorial guinea, eritrea, eswatini/swaziland, gabon, gambia/the gambia, guinea, guinea bissau, lesotho, malawi, mauritania, sao tome and principe/sao tome, seychelles, togo
A country in Asia
china, japan, india, south korea/korea, thailand
vietnam, indonesia, malaysia, singapore, philippines, north korea, pakistan, iran, iraq, israel, saudi arabia, turkey, afghanistan, russia
bangladesh, nepal, sri lanka, mongolia, cambodia, laos, myanmar/burma, taiwan, syria, lebanon, jordan, yemen, united arab emirates/uae, qatar, kuwait, kazakhstan, cyprus
bhutan, brunei, east timor/timor leste, maldives, oman, bahrain, uzbekistan, turkmenistan, tajikistan, kyrgyzstan, georgia, armenia, azerbaijan, palestine
A state of the USA
california, texas, new york, florida, hawaii
alaska, washington, nevada, arizona, colorado, ohio, georgia, illinois, massachusetts, new jersey, pennsylvania, virginia, michigan
utah, oregon, louisiana, tennessee, kentucky, north carolina, south carolina, alabama, mississippi, minnesota, wisconsin, maine, maryland, kansas, oklahoma, new mexico, montana, indiana, missouri, iowa
arkansas, connecticut, delaware, idaho, nebraska, new hampshire, north dakota, south dakota, rhode island, vermont, west virginia, wyoming
A capital city in Europe
london, paris, rome, berlin, madrid
lisbon, athens, amsterdam, brussels, vienna, dublin, stockholm, oslo, copenhagen, prague, budapest, warsaw, moscow, kyiv/kiev
helsinki, bern/berne, reykjavik, bucharest, sofia, belgrade, zagreb, riga, tallinn, vilnius, luxembourg, monaco, valletta, minsk
bratislava, ljubljana, tirana, skopje, podgorica, sarajevo, chisinau, pristina, vaduz, san marino, andorra la vella, vatican city, nicosia
A chemical element
oxygen, hydrogen, gold, iron, carbon
helium, silver, nitrogen, copper, sodium, calcium, potassium, zinc, lead, tin, chlorine, neon, aluminium/aluminum, uranium, mercury, magnesium, nickel, silicon, sulfur/sulphur, phosphorus, lithium, platinum, titanium
iodine, fluorine, argon, krypton, xenon, radon, radium, plutonium, tungsten, cobalt, chromium, manganese, boron, bromine, arsenic, barium, beryllium, caesium/cesium, palladium, polonium, strontium, bismuth, cadmium, antimony, einsteinium
actinium, americium, astatine, berkelium, bohrium, californium, cerium, copernicium, curium, darmstadtium, dubnium, dysprosium, erbium, europium, fermium, flerovium, francium, gadolinium, gallium, germanium, hafnium, hassium, holmium, indium, iridium, lanthanum, lawrencium, livermorium, lutetium, meitnerium, mendelevium, molybdenum, moscovium, neodymium, neptunium, nihonium, niobium, nobelium, oganesson, osmium, praseodymium, promethium, protactinium, rhenium, rhodium, roentgenium, rubidium, ruthenium, rutherfordium, samarium, scandium, seaborgium, selenium, tantalum, technetium, tellurium, tennessine, terbium, thallium, thorium, thulium, vanadium, ytterbium, yttrium, zirconium
A fruit
apple, banana, orange, strawberry, grape
pear, pineapple, mango, kiwi, watermelon, lemon, cherry, peach, raspberry, blueberry, melon, lime, plum
coconut, blackberry, papaya, apricot, fig, pomegranate, grapefruit, avocado, passion fruit, lychee, dragon fruit, nectarine, mandarin, tangerine, clementine, cranberry, date, tomato, guava, gooseberry
quince, persimmon, kumquat, durian, star fruit/carambola, jackfruit, mulberry, elderberry, redcurrant, blackcurrant, cloudberry, rambutan, mangosteen, medlar, tamarind, pomelo, yuzu, breadfruit, loquat, damson, satsuma, longan, soursop, physalis, bilberry, lingonberry, boysenberry, plantain, greengage
A vegetable
carrot, potato, broccoli, onion, lettuce
cucumber, cabbage, cauliflower, spinach, pea/peas, pepper, corn/sweetcorn, garlic, bean/beans, celery, tomato, sweet potato, pumpkin
courgette/zucchini, aubergine/eggplant, leek, beetroot/beet, radish, turnip, parsnip, asparagus, kale, brussels sprouts/brussels sprout, squash, artichoke, chilli/chili, mushroom, rocket/arugula
swede/rutabaga, kohlrabi, fennel, okra, chard/swiss chard, celeriac, pak choi/bok choy, endive, chicory, shallot, watercress, salsify, daikon, yam, romanesco, jerusalem artichoke, samphire, radicchio, cassava, butternut squash, horseradish, sorrel, taro
A musical instrument
guitar, piano, drums/drum, violin, flute
trumpet, saxophone, cello, clarinet, harp, bass/bass guitar, trombone, keyboard, recorder, tuba, ukulele, organ, triangle
oboe, viola, banjo, harmonica, accordion, bagpipes, xylophone, double bass, mandolin, tambourine, french horn, cymbals, piccolo, synthesizer, didgeridoo, maracas, bongos, lute, sitar
bassoon, glockenspiel, theremin, harpsichord, lyre, zither, hurdy gurdy, marimba, vibraphone, timpani, castanets, kazoo, ocarina, balalaika, bouzouki, celesta, cor anglais, euphonium, cornet, flugelhorn, koto, shamisen, erhu, oud, tabla, kalimba, dulcimer, djembe, melodica, alphorn, fiddle, concertina, sousaphone, pan pipes
A play by William Shakespeare
romeo and juliet, hamlet, macbeth, othello, a midsummer nights dream/midsummer nights dream
king lear, julius caesar, the tempest/tempest, much ado about nothing, the merchant of venice/merchant of venice, twelfth night
as you like it, the taming of the shrew/taming of the shrew, richard iii/richard the third, henry v/henry the fifth, antony and cleopatra, the winters tale/winters tale, richard ii/richard the second
titus andronicus, coriolanus, cymbeline, pericles, timon of athens, troilus and cressida, measure for measure, alls well that ends well, the comedy of errors/comedy of errors, loves labours lost, the merry wives of windsor/merry wives of windsor, the two gentlemen of verona/two gentlemen of verona, king john, henry iv/henry the fourth, henry vi/henry the sixth, henry viii/henry the eighth, the two noble kinsmen/two noble kinsmen
A breed of dog
labrador, poodle, german shepherd/alsatian, golden retriever, bulldog
beagle, chihuahua, pug, dalmatian, husky/siberian husky, rottweiler, boxer, dachshund/sausage dog, border collie/collie, great dane, greyhound, french bulldog, corgi, jack russell/jack russell terrier
dobermann/doberman, cocker spaniel/spaniel, shih tzu, saint bernard/st bernard, yorkshire terrier/yorkie, pomeranian, whippet, maltese, akita, chow chow, bull terrier, irish setter, basset hound, shiba inu, australian shepherd, schnauzer, mastiff, bloodhound, pointer, west highland terrier/westie
weimaraner, vizsla, basenji, saluki, afghan hound, borzoi, irish wolfhound, newfoundland, leonberger, samoyed, pekingese, papillon, lhasa apso, rhodesian ridgeback, bichon frise, komondor, puli, havanese, keeshond, airedale terrier/airedale, bernese mountain dog, alaskan malamute/malamute, shar pei, lurcher, otterhound, old english sheepdog, kelpie, cane corso, briard, affenpinscher, schipperke, deerhound, border terrier, cairn terrier, scottish terrier, foxhound
A god or goddess of ancient Greece
zeus, poseidon, hades, athena, aphrodite
apollo, ares, hermes, artemis, hera, dionysus
demeter, hephaestus, eros, pan, persephone, nike, gaia, helios, chronos, cronus/kronos
hestia, hecate, iris, nemesis, nyx, eos, selene, hypnos, thanatos, morpheus, tyche, hebe, rhea, themis, asclepius, uranus/ouranos, eris, leto, triton, aeolus, proteus, hygieia, metis, mnemosyne, erebus, hyperion, oceanus, tethys, boreas, zephyrus, phobos, deimos, amphitrite, eileithyia, pontus, priapus
A letter of the Greek alphabet
alpha, beta, omega, pi, delta
gamma, sigma, theta, lambda, epsilon
zeta, phi, psi, omicron, kappa, mu, iota, chi
eta, nu, xi, rho, tau, upsilon
A bone in the human body
skull, rib/ribs, spine/backbone, femur/thigh bone, jaw/mandible/jawbone
pelvis, collarbone/clavicle, shoulder blade/scapula, kneecap/patella, tibia/shin bone/shinbone, fibula, humerus, radius, ulna, vertebra/vertebrae
sternum/breastbone, coccyx/tailbone, sacrum, cheekbone/zygomatic, metacarpal/metacarpals, metatarsal/metatarsals, stapes/stirrup, heel bone/calcaneus, phalanges/phalanx, finger bone, toe bone
hyoid, malleus/hammer, incus/anvil, talus, navicular, cuboid, scaphoid, lunate, hamate, capitate, trapezium, trapezoid, pisiform, triquetrum, ethmoid, sphenoid, vomer, maxilla, atlas, axis, ilium, ischium, pubis, occipital, parietal, temporal, frontal, lacrimal, palatine, cuneiform, nasal/nasal bone
A tree
oak, pine, apple/apple tree, palm, willow
birch, maple, beech, ash, cherry, elm, fir, chestnut, cedar, holly, sycamore, walnut
poplar, spruce, yew, eucalyptus/gum tree, redwood, olive, lime/linden, hazel, juniper, alder, larch, cypress, magnolia, baobab, acacia, mahogany, teak, pear, plum, fig, lemon, orange
aspen, rowan, hornbeam, ginkgo, monkey puzzle, sequoia, banyan, jacaranda, hawthorn, elder, laburnum, tulip tree, plane, whitebeam, hickory, ebony, balsa, rubber tree, mangrove, wattle, hemlock, tamarind, cacao, kapok, laurel, medlar, mulberry, sweetgum, catalpa, carob
A bird
robin, eagle, pigeon, owl, parrot
crow, sparrow, duck, swan, penguin, seagull/gull, chicken, blackbird, magpie, flamingo, ostrich, hawk, falcon, peacock, raven, goose, turkey
swallow, kingfisher, woodpecker, starling, heron, puffin, pelican, stork, vulture, hummingbird, toucan, cuckoo, thrush, finch, blue tit, wren, jay, dove, emu, kiwi, albatross, canary, budgerigar/budgie, kookaburra, buzzard, kestrel, osprey, cockatoo, nightingale, lark, skylark, pheasant, quail, partridge
hoopoe, dunnock, nuthatch, treecreeper, bittern, curlew, lapwing, oystercatcher, avocet, godwit, cormorant, gannet, guillemot, razorbill, moorhen, coot, grebe, siskin, bullfinch, chaffinch, goldfinch, greenfinch, linnet, waxwing, wagtail, jackdaw, rook, chough, kite, harrier, merlin, condor, cassowary, rhea, ibis, spoonbill, crane, bustard, shrike, swift, martin, nightjar, hornbill, macaw, cockatiel, lyrebird, quetzal, secretary bird, shoebill, snipe, woodcock, sandpiper, plover, tern, petrel, skua, warbler, oriole, cardinal, dodo
An animal that lives in the sea
shark, whale, dolphin, octopus, jellyfish
seal, crab, lobster, squid, starfish, clownfish, seahorse, tuna, turtle/sea turtle, stingray, orca/killer whale, shrimp, sea lion
walrus, manta ray, swordfish, eel, blue whale, sea urchin, oyster, cod, salmon, mussel, clam, coral, prawn, barracuda, mackerel, herring, sardine, manatee, cuttlefish, narwhal, hammerhead/hammerhead shark, angler fish/anglerfish, pufferfish, humpback whale, beluga, porpoise, sea otter
nautilus, sea cucumber, dugong, barnacle, sea anemone/anemone, krill, sunfish, lionfish, moray eel, coelacanth, lamprey, hagfish, flounder, halibut, haddock, plaice, sole, turbot, monkfish, snapper, grouper, wrasse, parrotfish, blobfish, sea slug/nudibranch, limpet, whelk, winkle, scallop, abalone, conch, hermit crab, horseshoe crab, mantis shrimp, sea snake, sea sponge/sponge, marlin, anchovy, sprat, copepod, sea spider, vampire squid, sperm whale, minke whale, wobbegong, brittle star, remora
A cheese
cheddar, mozzarella, brie, parmesan, feta
camembert, gouda, edam, halloumi, blue cheese, cream cheese, emmental, stilton, goats cheese, ricotta, cottage cheese, swiss/swiss cheese
gorgonzola, roquefort, gruyere, manchego, mascarpone, red leicester, pecorino, provolone, wensleydale, paneer, monterey jack, double gloucester, burrata, raclette, havarti
munster, reblochon, comte, taleggio, limburger, jarlsberg, boursin, cheshire, caerphilly, lancashire, cornish yarg/yarg, grana padano, asiago, fontina, vacherin, appenzeller, tilsit, port salut, epoisses, saint nectaire, morbier, cantal, quark, colby, dolcelatte, bel paese, tete de moine, saint agur, stinking bishop, chaource, idiazabal, pepper jack
A shape of pasta
spaghetti, penne, macaroni, fusilli, lasagne/lasagna
tagliatelle, ravioli, farfalle/bows, linguine, rigatoni, tortellini, conchiglie/shells
fettuccine, cannelloni, orzo, vermicelli, pappardelle, gnocchi, orecchiette, angel hair/capellini
bucatini, ditalini, cavatappi, casarecce, campanelle, radiatori, ziti, tortelloni, mafalda/mafaldine, paccheri, stelline, trofie, strozzapreti, rotelle, bigoli, garganelli, cavatelli, gemelli, manicotti, agnolotti, tagliolini, pici, lumache, fregola, gigli, spaghettoni
A herb or a spice
basil, parsley, mint, cinnamon, pepper/black pepper
oregano, thyme, rosemary, coriander/cilantro, ginger, garlic, cumin, turmeric, chilli/chili, paprika, sage, chives
nutmeg, cloves/clove, dill, saffron, cardamom, tarragon, bay leaf/bay, vanilla, mustard, star anise, fennel, lemongrass, marjoram, cayenne/cayenne pepper
sumac, fenugreek, asafoetida, lovage, chervil, sorrel, hyssop, caraway, juniper, mace, allspice, galangal, borage, savory, epazote, nigella, anise, wasabi, horseradish, lemon balm, curry leaf, shiso, zaatar, sichuan pepper, annatto, tamarind
A sport of the Summer Olympics
football/soccer, swimming, tennis, athletics/running, basketball
gymnastics, volleyball, boxing, rowing, cycling, diving, hockey/field hockey, golf, judo, sailing, archery, fencing, skateboarding, surfing, weightlifting, table tennis, badminton, rugby/rugby sevens
handball, taekwondo, wrestling, triathlon, equestrian/horse riding, shooting, canoeing, kayaking, water polo, beach volleyball, bmx, marathon, high jump, long jump, javelin, pole vault, baseball, karate, climbing/sport climbing, breaking/breakdancing, mountain biking
modern pentathlon, softball, artistic swimming/synchronised swimming, trampoline/trampolining, rhythmic gymnastics, discus, hammer throw/hammer, shot put, decathlon, heptathlon, steeplechase, triple jump, race walking, keirin, omnium, dressage, eventing, show jumping, canoe slalom, tug of war, lacrosse, polo, cricket, squash, hurdles
A programming language
python, java, javascript, c++/cpp, c
c#/c sharp/csharp, php, html, ruby, swift, typescript, sql, rust, go/golang, basic, scratch, visual basic
kotlin, r, perl, pascal, fortran, cobol, lua, haskell, matlab, assembly/assembler, objective c, scala, dart, bash, lisp, julia
prolog, erlang, elixir, clojure, ocaml, scheme, ada, smalltalk, algol, forth, apl, racket, fsharp/f sharp, groovy, zig, nim, elm, crystal, awk, tcl, logo, delphi, simula, vhdl, verilog, eiffel, idris, coq, postscript, actionscript, coffeescript, solidity, abap, piet, befunge, powershell
A dinosaur
tyrannosaurus/tyrannosaurus rex/t rex/trex, triceratops, stegosaurus, velociraptor/raptor, diplodocus
brachiosaurus, spinosaurus, ankylosaurus, iguanodon, brontosaurus, allosaurus
apatosaurus, parasaurolophus, pachycephalosaurus, megalosaurus, dilophosaurus, carnotaurus, giganotosaurus, utahraptor, baryonyx, archaeopteryx, compsognathus, deinonychus, protoceratops, gallimimus, oviraptor, styracosaurus
coelophysis, plateosaurus, therizinosaurus, maiasaura, hadrosaurus, corythosaurus, lambeosaurus, edmontosaurus, kentrosaurus, camarasaurus, argentinosaurus, ceratosaurus, albertosaurus, tarbosaurus, troodon, microraptor, herrerasaurus, eoraptor, massospondylus, heterodontosaurus, hypsilophodon, ornithomimus, struthiomimus, deinocheirus, psittacosaurus, centrosaurus, torosaurus, euoplocephalus, mamenchisaurus, titanosaurus, carcharodontosaurus, suchomimus, amargasaurus, nodosaurus, stygimoloch, pachyrhinosaurus, sinosauropteryx, yutyrannus
A gemstone
diamond, ruby, emerald, sapphire, pearl
amethyst, opal, topaz, jade, garnet, turquoise, amber, quartz, onyx, aquamarine
moonstone, citrine, peridot, agate, lapis lazuli, tourmaline, jasper, tanzanite, rose quartz, zircon, malachite, bloodstone, obsidian, alexandrite, tigers eye
spinel, carnelian, morganite, chalcedony, sardonyx, beryl, chrysoprase, labradorite, sunstone, heliodor, iolite, kunzite, rhodochrosite, rhodonite, hematite, jet, coral, fluorite, sodalite, tsavorite, larimar, benitoite, taaffeite, painite, sphene, andalusite, apatite, charoite, sugilite, ametrine, moissanite, chrysoberyl, red beryl
The last name of a president of the USA
trump, obama, biden, lincoln, washington
bush, clinton, kennedy, reagan, nixon, roosevelt, jefferson
carter, ford, eisenhower, johnson, truman, wilson, adams, jackson, grant, hoover, monroe, madison
coolidge, taft, harding, mckinley, cleveland, harrison, arthur, garfield, hayes, buchanan, pierce, fillmore, taylor, polk, tyler, van buren
A money of the world
dollar, euro, pound, yen, rupee
franc, peso, yuan/renminbi, won, ruble/rouble, krone, krona, real, rand, lira, dinar
zloty, forint, baht, dirham, riyal/rial, shekel, ringgit, dong, rupiah, koruna, shilling, hryvnia, bitcoin
lek, leu, lev, dram, lari, manat, tenge, som, somoni, tugrik, kip, riel, kyat, taka, ngultrum, rufiyaa, pataca, naira, cedi, birr, kwacha, kwanza, metical, pula, dalasi, leone, ariary, ouguiya, lempira, quetzal, colon, cordoba, balboa, guarani, boliviano, sol, bolivar, gourde, kina, vatu, tala, paanga, denar, mark, loti, lilangeni, nakfa
A moon in our solar system
moon/the moon/our moon/luna
europa, titan, io, ganymede, callisto
enceladus, triton, phobos, deimos, mimas, charon, titania, oberon
rhea, iapetus, dione, tethys, miranda, ariel, umbriel, hyperion, phoebe, janus, epimetheus, pandora, prometheus, atlas, pan, daphnis, amalthea, himalia, thebe, metis, adrastea, nereid, proteus, larissa, galatea, despina, thalassa, naiad, puck, sycorax, caliban, prospero, nix, hydra, kerberos, styx, calypso, telesto, helene, elara, leda, pasiphae, carme, ananke, lysithea, sinope, cordelia, ophelia, bianca, cressida, desdemona, juliet, portia, rosalind, belinda
`;
export const plain = (text) => text.toLowerCase().replace(/&/g, "and").replace(/[^a-z0-9+#]/g, "");
const rows = list.trim().split("\n");
/** [{ask, answers: Map from a plain spelling to {name, band}, all: [[names of band 0], …]}] */
export const QUESTIONS = Array.from({ length: rows.length / 5 }, (_, i) => {
  const [ask, ...bands] = rows.slice(i * 5, i * 5 + 5), answers = new Map(), all = bands.map((line, band) => line.split(", ").map((one) => { const ways = one.split("/"), entry = { name: ways[0], band }; for (const w of ways) if (!answers.has(plain(w))) answers.set(plain(w), entry); return entry.name; }));
  return { ask, answers, all };
});
/** One letter wrong, missing, too many, or two that changed places. */
export function close(a, b) { if (a === b) return true; if (Math.abs(a.length - b.length) > 1) return false; let i = 0; while (i < a.length && a[i] === b[i]) i++; const x = a.slice(i), y = b.slice(i); return x.slice(1) === y.slice(1) || x === y.slice(1) || x.slice(1) === y || (x[0] === y[1] && x[1] === y[0] && x.slice(2) === y.slice(2)); }
/** What an answer is worth: {name, band} or null. A small slip of the pen is forgiven in longer words. */
export function judge(question, text) {
  const t = plain(text); if (!t) return null; for (const w of [t, t.replace(/^(the|a|an)(?=...)/, ""), t.replace(/s$/, ""), t.replace(/es$/, ""), t.replace(/ies$/, "y"), `${t}s`]) if (question.answers.has(w)) return question.answers.get(w); if (t.length < 5) return null;
  const near = new Set(); for (const [w, entry] of question.answers) if (w.length > 4 && close(t, w)) near.add(entry); return near.size === 1 ? [...near][0] : null;
}
