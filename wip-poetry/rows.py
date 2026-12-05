# (author_key, title, pg_ids, pub_display, form, poems, start_marker, end_marker, pub_note)
P, E = "poetry", "essay"
NEW = [
 ("Spenser", "The Shepheardes Calender", "42607", "1579", P, r"re:([A-Z]+)\. ÆGLOGA [A-Z]+\. ARGUMENT\.", r"^\s*JANUARIE\. ÆGLOGA PRIMA", r"^\s*EPILOGUE\.", ""),
 ("Spenser", "The Faerie Queene", "15272", "1590", P, "single", r"^\s*CANTO I\s*$", r"^NOTES\s*$", "Books I–III 1590; Books IV–VI 1596. Quoted from Book I."),
 ("Sidney", "Astrophel and Stella", "56375", "1591", P, "single", r"^SIR P\. S\. HIS ASTROPHEL AND _STELLA_\.\s*$", r"^Finis Syr P\. S\.", "Published after Sidney's death; written in the early 1580s."),
 ("Shakespeare", "Sonnets", "1041", "1609", P, "sonnet", r"^ *I\s*$", "", ""),
 ("Marlowe", "Hero and Leander", "18781", "1598", P, "single", r"^\s*FIRST SESTIAD", "", "Published after Marlowe's death."),
 ("Donne", "Songs and Sonnets", "48688", "1633", P, r"re:_([^_]+?)\.?_\.?+apparatus", r"^SONGS _AND_ SONETS\.\s*$", r"^EPIGRAMS\.", "First printed in Poems (1633), after Donne's death; quoted from Grierson's 1912 edition."),
 ("Herrick", "Hesperides", "22421", "1648", P, "", r"^HESPERIDES\.\s*$", r"^NOTES\.\s*$", ""),
 ("Milton", "Paradise Lost", "20", "1667", P, "single", r"^\s*BOOK I\.\s*$", "", "Quoted from the first edition, in ten books; the second edition (1674) has twelve."),
 ("Milton", "Paradise Regained", "58", "1671", P, "single", r"^THE FIRST BOOK\s*$", "", ""),
 ("Pope", "The Rape of the Lock", "9800", "1714", P, "single", r"^CANTO I\s*$", r"^CONTENTS OF THE ESSAY ON CRITICISM", "A two-canto version appeared in 1712; the five-canto version of 1714 is quoted."),
 ("Pope", "An Essay on Criticism", "7409", "1711", P, "single", r"^PART I\.\s*$", r"^LINE NOTES", ""),
 ("Pope", "An Essay on Man", "2428", "1733–34", P, "single", r"^EPISTLE I\.\s*$", r"^THE UNIVERSAL PRAYER", ""),
 ("Wheatley", "Poems on Various Subjects, Religious and Moral", "409", "1773", P, "", r"^\s*O N  V I R T U E\.", r"^\s*A REBUS, by I\. B\.", ""),
 ("Cowper", "The Task", "3698", "1785", P, "single", r"^BOOK I\.\s*$", r"^THE DIVERTING HISTORY OF JOHN GILPIN", ""),
 ("Blake", "Songs of Innocence and of Experience", "1934", "1794", P, "", r"^SONGS OF INNOCENCE\s*$", "", "Songs of Innocence appeared alone in 1789."),
 ("Wordsworth", "Poems, in Two Volumes", "8774 8824", "1807", P, "+stars+capsub", r"^TO THE DAISY\.\s*$ || ^POEMS _WRITTEN DURING A TOUR_ IN SCOTLAND\.", r"^NOTE I\.\s*$|^END OF THE FIRST VOLUME", "",
     # Three sonnets translated from Michelangelo: not Wordsworth's own.
     r"^10\. FROM THE ITALIAN OF MICHAEL ANGELO\. >> ^13\.\s*$"),

 ("Coleridge", "The Rime of the Ancient Mariner", "151", "1798", P, "single", r"^PART THE FIRST\.\s*$", "", "First published in Lyrical Ballads (1798); quoted from Coleridge's later revised text."),
 ("Coleridge", "Christabel", "8208", "1816", P, "single", r"^CHRISTABEL\s*$", r"^KUBLA KHAN", ""),
 ("Byron", "Childe Harold's Pilgrimage", "5131", "1812–18", P, "single", r"^CANTO THE FIRST\.\s*$", r"^Footnotes:", "Published in four cantos, 1812–18."),
 ("Byron", "Don Juan", "21700", "1819–24", P, "single", r"^CANTO THE FIRST\s*$", "", "Published in parts, 1819–24."),
 ("Shelley (Percy)", "Alastor", "4797", "1816", P, "single", r"^ALASTOR: OR, THE SPIRIT OF SOLITUDE\.\s*$", r"^NOTE ON ALASTOR", ""),
 ("Shelley (Percy)", "Adonais", "10119", "1821", P, "single", "I weep for Adonais--he is dead!", r"^CANCELLED PASSAGES OF ADONAIS", ""),
 ("Keats", "Poems", "8209", "1817", P, "", r"^DEDICATION\.\s*$", r"^_Finis_\.", ""),
 ("Keats", "Endymion", "24280", "1818", P, "single", r"^BOOK I\.\s*$", r"^\s*THE END\.", ""),
 ("Keats", "Lamia, Isabella, The Eve of St. Agnes, and Other Poems", "23684", "1820", P, "sub", r"^LAMIA\.\s*$", r"^THE END\.\s*$", ""),

 ("Browning (Elizabeth)", "Sonnets from the Portuguese", "2002", "1850", P, "sonnet", r"^ *I\s*$", "", "First published in Poems (1850)."),
 ("Browning (Elizabeth)", "Aurora Leigh", "56621", "1856", P, "single", r"^\s*FIRST BOOK\.\s*$", r"^\s*THE END\.\s*$", ""),
 ("Tennyson", "In Memoriam A. H. H.", "70950", "1850", P, "single", r"^\s*IN MEMORIAM\.\s*$", r"^\s*THE END\.\s*$", ""),
 ("Tennyson", "Maud, and Other Poems", "56913", "1855", P, "", r"^MAUD\.?\s*$", r"^BRADBURY AND EVANS, PRINTERS", "Quoted from a later printing (\"A New Edition\")."),
 ("Tennyson", "Idylls of the King", "610", "1859–85", P, r"re:(Dedication|The Coming of Arthur|Gareth and Lynette|The Marriage of Geraint|Geraint and Enid|Balin and Balan|Merlin and Vivien|Lancelot and Elaine|The Holy Grail|Pelleas and Ettarre|The Last Tournament|Guinevere|The Passing of Arthur|To the Queen)", r"^\s+Dedication\s*$", "", "The first four idylls appeared in 1859; the full sequence of twelve, quoted here, was completed in 1885."),
 ("Browning (Robert)", "The Pied Piper of Hamelin", "18343", "1842", P, "single", r"^THE PIED PIPER OF HAMELIN\s*$", r"^\s*First published 1888", "First published in Dramatic Lyrics (1842)."),
 ("Browning (Robert)", "Christmas-Eve", "6670", "1850", P, "single", r"^\s*I\s*$", "", "First published in Christmas-Eve and Easter-Day (1850)."),
 ("Longfellow", "Evangeline", "2039", "1847", P, "single", "THIS is the forest primeval", "", ""),
 ("Longfellow", "The Song of Hiawatha", "30795", "1855", P, "", r"^INTRODUCTION\.\s*$", r"^THE SKELETON IN ARMOR\.", ""),
 ("Whittier", "Snow-Bound", "20226", "1866", P, "single", r"^SNOW BOUND\.\s*$", "", ""),
 ("Whitman", "Leaves of Grass", "1322", "1855", P, "+col0+wrap", r"^BOOK I\.  INSCRIPTIONS", "", "First edition 1855; quoted from the text of the final edition (1891–92), which Whitman had revised and greatly enlarged."),
 # --- Victorian batch ---
 ("Arnold", "The Scholar-Gypsy", "54985", "1853", P, "single", r"^^_THE SCHOLAR-GYPSY\._", r"^_THYRSIS\._", "First published in Poems (1853); quoted from a later collected edition."),
 ("Rossetti", "Goblin Market and Other Poems", "16950", "1862", P, "+speakers", r"^GOBLIN MARKET, AND OTHER POEMS, 1862\s*$", r"^THE PRINCE'S PROGRESS, AND OTHER POEMS, 1866", "Quoted from the collected Poems (1904), edited by W. M. Rossetti."),
 ("Rossetti", "The Prince's Progress and Other Poems", "16950", "1866", P, "", r"^^THE PRINCE'S PROGRESS, AND OTHER POEMS, 1866", r"^MISCELLANEOUS POEMS, 1848-69", "Quoted from the collected Poems (1904), edited by W. M. Rossetti."),
 ("Swinburne", "Poems and Ballads", "35402", "1866", P, "sub+wraplc", r"^A BALLAD OF LIFE\s*$", "", "",
     # A song translated from the French and two folk ballads translated from Breton and
     # Finnish; and two verse dramas whose speakers' names are set as headings.
     r"^SONG BEFORE DEATH\s*$ >> ^ROCOCO\s*$ ;; ^MAY JANET\s*$ >> ^THE SEA-SWALLOWS\s*$ ;; "
     r"^ +EXPLICIT LAUS VENERIS\. >> ^THE TRIUMPH OF TIME\s*$ ;; ^THE MASQUE OF QUEEN BERSABE\s*$ >> ^ST\. DOROTHY\s*$"),
 ("Swinburne", "Songs before Sunrise", "4072", "1871", P, "sub+numparts", r"^PRELUDE\s*$", r"^NOTES\s*$", "",
     r"^THE LITANY OF NATIONS\s*$ >> ^HERTHA\s*$"),  # its speakers (nations) are set as headings
 ("Dickinson", "Poems", "2678", "1890", P, "firstline", r"^\s+LIFE\.\s*$", "", "Published after Dickinson's death; quoted from the 1890 text edited by Mabel Loomis Todd and T. W. Higginson, who regularised some of her wording and punctuation."),
 ("Dickinson", "Poems, Second Series", "2679", "1891", P, "firstline", r"^\s+LIFE\.\s*$", "", "Published after Dickinson's death; quoted from the 1891 text edited by T. W. Higginson and Mabel Loomis Todd, who regularised some of her wording and punctuation."),
 ("Hopkins", "Poems", "22403", "1918", P, # mode below
     # "_12\nThe Windhover:" - a number, then the title in italics; a second line continues
     # the title only after "of", "we" or "Beautiful" or before "OF" ("THE WRECK / OF THE
     # DEUTSCHLAND"); otherwise further lines are a subtitle or dedication.
     r"re:_\d+\n([^\n]+?(?:(?<= of)\n[^\n]+?|(?<= we)\n[^\n]+?|(?<=Beautiful)\n[^\n]+?|\n(?=OF )[^\n]+?)?)[_:]?(?:\n[^\n]+)*+lead",
     r"^_EARLY POEMS_", r"^UNFINISHED POEMS", "Published after Hopkins's death, edited by Robert Bridges.",
     r"^To Christ our Lord_ >> ^I CAUGHT"),  # a dedication set apart from its title
 # --- Hardy to Yeats ---
 ("Hardy", "Wessex Poems and Other Verses", "3167", "1898", P, "", r"^THE TEMPORARY THE ALL\s*$", "", "Quoted from a 1919 Macmillan printing."),
 ("Hardy", "Poems of the Past and the Present", "3168", "1901", P, "", r"^WAR POEMS\s*$", r"^FOOTNOTES\s*$", "Quoted from a 1919 Macmillan printing.",
     r"^IMITATIONS, ETC\.\s*$ >> ^RETROSPECT\s*$"),  # translations from Sappho, Catullus, Schiller, Heine, Hugo, Bembo
 # Poe: only the poems of The Raven and Other Poems (1845), per the Poe Society's transcription
 # of its contents (eapoe.org/works/editions/raopc.htm); Ingram's edition adds later poems.
 ("Poe", "The Raven and Other Poems", "10031", "1845", P, "", r"^THE RAVEN\.\s*$", r"^\s*DOUBTFUL POEMS",
     "Quoted from John H. Ingram's later edition of Poe's poems.",
     r"^THE BELLS,\s*$ >> ^TO F--\s*$ ;; ^ELDORADO\.\s*$ >> ^EULALIE\. ;; ^A DREAM WITHIN A DREAM\. >> ^THE CITY IN THE SEA\. ;; "
     r"^TO----\n(?=\s*I heed not) >> ^TO----\s*$ ;; ^SPIRITS OF THE DEAD\. >> ^A DREAM\.\s*$ ;; ^EVENING STAR\. >> ^NOTES\.\s*$ ;; "
     r"^NOTES\.\s*$ >> ^\s*POEMS OF MANHOOD|^SONNET--TO SCIENCE|^\s*DOUBTFUL POEMS"),
 ("Kipling", "Barrack-Room Ballads", "2819", "1892", P, "+col0", r"^Danny Deever\s*$", r"^Second Series \(1896\)", "The first series only; quoted from Project Gutenberg's text."),
 ("Housman", "A Shropshire Lad", "5720", "1896", P, "", r"^\s+I\s*$", "", ""),
 ("Housman", "Last Poems", "7848", "1922", P, "", r"^\s+We'll to the woods no more,\s*$", "", ""),
 # Gutenberg gives two texts; "Version One" matches the first edition's wording (hunted thought,
 # empty place, our guardsman, adder-bitten) as in CELT's transcription of the 1899 Smithers reprint.
 ("Wilde", "The Ballad of Reading Gaol", "301", "1898", P, "single", r"^Version One\s*$", r"^Version Two\s*$", "Published under the name C.3.3."),
 ("Crane", "The Black Riders and Other Lines", "40786", "1895", P, "firstline", r"^\s+I\s*$", "", "Quoted from a 1905 reprint."),
 ("Yeats", "The Wind Among the Reeds", "32233", "1899", P, "", r"^THE HOSTING OF THE SIDHE\s*$", r"^NOTES\s*$", "Quoted from the fourth edition (1903)."),
 ("Yeats", "Responsibilities", "36865", "1914", P, "+speakers", r"^  _Pardon, old fathers", r"^FROM THE GREEN HELMET AND OTHER POEMS\s*$", "Quoted from the 1916 Macmillan edition, Responsibilities and Other Poems."),
 ("Yeats", "The Wild Swans at Coole", "32491", "1919", P, "+speakers", r"^THE WILD SWANS AT COOLE\s*$", r"^NOTE\s*$", "This enlarged edition followed a shorter one of 1917.",
     r"^THE SAINT AND THE HUNCHBACK\s*$ >> ^TWO SONGS OF A FOOL\s*$"),  # a dialogue under its speakers' names
 # --- American and British poets, 1897-1929 ---
 ("Robinson", "The Children of the Night", "313", "1897", P, "+col0", r"^The Children of the Night\s*$", "", "Quoted from a 1905 printing."),
 ("Robinson", "The Man Against the Sky", "1035", "1916", P, "+col0", r"^Flammonde\s*$", "", ""),
 # Titles (the speakers' names) stand alone on a line; the free verse is set flush left too.
 ("Masters", "Spoon River Anthology", "1280", "1915", P, r"re:([A-Z][A-Za-z’'. ,-]{0,44}[A-Za-z])+joinlong", r"^The Hill\s*$", r"^The Spooniad\s*$",
     "Quoted from the enlarged edition of 1916, which added further epitaphs."),
 ("Frost", "A Boy's Will", "3021", "1913", P, "+col0", r"^Into My Own\s*$", "", ""),
 ("Frost", "North of Boston", "3026", "1914", P, "+col0", r"^THE PASTURE\s*$", "", "", r"^CONTENTS\s*$ >> ^Mending Wall\s*$"),
 ("Frost", "Mountain Interval", "29345", "1916", P, "sub", r"^_THE ROAD NOT TAKEN_\s*$", r"^SOME RECENT POETRY\s*$", "Quoted from a 1931 printing."),
 ("Brooke", "1914 and Other Poems", "33902", "1915", P, "", r"^I\. PEACE\s*$", r"^\s*PRINTED AT THE COMPLETE PRESS", "Published after Brooke's death."),
 ("Owen", "Poems", "1034", "1920", P, "+col0", r"^Strange Meeting\s*$", r"^Appendix\s*$", "Published after Owen's death, with an introduction by Siegfried Sassoon."),
 ("Sassoon", "Counter-Attack and Other Poems", "8930", "1918", P, "", r"^^PRELUDE: THE TROOPS\s*$", "", ""),
 ("Thomas", "Poems", "22423", "1917", P, "", r"^THE TRUMPET\s*$", r"^THE END\s*$", "Published after Thomas's death."),
 ("Eliot (T. S.)", "Prufrock and Other Observations", "1459", "1917", P, "+col0", r"^The Love Song of J. Alfred Prufrock\s*$", "", "", r"^  _S’io credesse >> ^ Let us go then"),
 ("H. D.", "Sea Garden", "28665", "1916", P, "", r"^SEA ROSE\s*$", r"^CHISWICK PRESS", ""),
 ("H. D.", "Hymen", "28666", "1921", P, "", r"^^HYMEN\s*$", r"^_Printed in England", ""),
 ("Lowell", "Sword Blades and Poppy Seed", "1020", "1914", P, "+col0", r"^Sword Blades And Poppy Seed\s*$", r"^\[End of original text\.\]", "", r"^The Basket\s*$ >> ^The Book of Hours of Sister Clotilde\s*$"),
 ("Lowell", "Men, Women and Ghosts", "841", "1916", P, "+col0", r"^^FIGURINES IN OLD SAXE\s*$", r"^Some Books by Amy Lowell", "", r"^The Cross-Roads\s*$ >> ^A Roxbury Garden\s*$ ;; ^Malmaison\s*$ >> ^The Hammers\s*$ ;; ^The Allies\s*$ >> ^The Painter on Silk\s*$ ;; ^The Paper Windmill\s*$ >> ^The Red Lacquer Music-Stand\s*$ ;; ^Spring Day\s*$ >> ^The Dinner-Party\s*$ ;; ^ +I\s*\n\s*\n Red Slippers\s*$ >> ^ +II\s*$"),
 ("Teasdale", "Rivers to the Sea", "596", "1915", P, "", r"^  I\s*$", "", "", r"^  \.\s*$ >> ^  [A-Z]"),
 ("Teasdale", "Flame and Shadow", "591", "1920", P, r"re:(?:[IVXLC]+\.?\s+)?(?![IVXLC]+\.?$)([“\"]?[A-Z][A-Za-z’'. ,:?!-]{0,50}[A-Za-z?!”\"])", r"^^      I\s*$", r"^  \[End of original text", ""),
 ("Millay", "Renascence and Other Poems", "109", "1917", P, r"re:(?:[IVXLC]+\.?\s+)?(?![IVXLC]+\.?$)([“\"]?[A-Z][A-Za-z’'. ,:?!-]{0,50}[A-Za-z?!”\"])", r"^^  Renascence\s*$", "", ""),
 ("Millay", "A Few Figs from Thistles", "4399", "1920", P, r"re:(?:[IVXLC]+\.?\s+)?(?![IVXLC]+\.?$)([“\"]?[A-Z][A-Za-z’'. ,:?!-]{0,50}[A-Za-z?!”\"])", r"^  First Fig\s*$", "", "Quoted from the enlarged edition of 1922, which added several poems."),
 ("Millay", "Second April", "1247", "1921", P, "", r"^SPRING\s*$", "", ""),
 ("Stevens", "Harmonium", "78743", "1923", P, "+col0", r"^Earthy Anecdote\s*$", r"^THE END\s*$", ""),
 ("Williams", "Al Que Quiere!", "51997", "1917", P, "", r"^ +SUB TERRA\s*$", "", "", r"^        (?:_A Rococo Study_|ADVENT|CLARITY|BROADWAY|PATERSON--THE STRIKE|ABROAD|SOOTHSAY|ST\. JAMES’ GROVE)\s*$ >> ^    \S"),
 ("Williams", "Sour Grapes", "35667", "1921", P, "", r"^THE LATE SINGER\s*$", "", ""),
 ("Moore", "Poems", "62833", "1921", P, "+runon", r"^PEDANTIC LITERALIST\s*$", r"^ +Printed at the Pelican Press", "Published in London by the Egoist Press."),
 ("McKay", "Harlem Shadows", "64989", "1922", P, "", r"^ +THE EASTER FLOWER\s*$", "", ""),
 ("Johnson (James Weldon)", "Fifty Years and Other Poems", "17884", "1917", P, "+longverse", r"^FIFTY YEARS\s*$", "", "", r"^SONNET\s+\(_From the Spanish >> ^BEFORE A PAINTING\s*$"),
 ("Hughes", "The Weary Blues", "74745", "1926", P, "+center", r"^^ +PROEM\s*$", r"^ +Transcriber’s Notes", "", r"^ +♦ “[^\n]*” replaced with “[^\n]*$ >> ^\s*$"),
 ("Cullen", "Color", "70543", "1925", P, "+col0", r"^^_To You Who Read My Book_\s*$", r"^TRANSCRIBER’S NOTES", ""),
 ("Cullen", "The Black Christ and Other Poems", "77442", "1929", P, "+col0", r"^^_Varia_\s*$", r"^Transcriber's Notes", ""),
]
STATUS = {}
# (author_key, author_id, display_name, birth_year, born_display, died_display, gutenberg_name, dates_status)
AUTHORS = []
_A = [  # key, display, birth_year, born_display, died, catalog-surname-substring
 ("Hardy", "Thomas Hardy", 1840, "1840", "1928", "Hardy, Thomas"),
 ("Spenser", "Edmund Spenser", 1552, "c. 1552", "1599", "Spenser, Edmund"),
 ("Sidney", "Philip Sidney", 1554, "1554", "1586", "Sidney, Philip"),
 ("Donne", "John Donne", 1572, "1572", "1631", "Donne, John"),
 ("Herrick", "Robert Herrick", 1591, "1591", "1674", "Herrick, Robert, 1591"),
 ("Milton", "John Milton", 1608, "1608", "1674", "Milton, John"),
 ("Pope", "Alexander Pope", 1688, "1688", "1744", "Pope, Alexander"),
 ("Wheatley", "Phillis Wheatley", 1753, "c. 1753", "1784", "Wheatley, Phillis"),
 ("Cowper", "William Cowper", 1731, "1731", "1800", "Cowper, William"),
 ("Blake", "William Blake", 1757, "1757", "1827", "Blake, William"),
 ("Wordsworth", "William Wordsworth", 1770, "1770", "1850", "Wordsworth, William"),
 ("Coleridge", "Samuel Taylor Coleridge", 1772, "1772", "1834", "Coleridge, Samuel Taylor"),
 ("Byron", "Lord Byron", 1788, "1788", "1824", "Byron, George Gordon Byron"),
 ("Shelley (Percy)", "Percy Bysshe Shelley", 1792, "1792", "1822", "Shelley, Percy Bysshe"),
 ("Keats", "John Keats", 1795, "1795", "1821", "Keats, John"),
 ("Browning (Elizabeth)", "Elizabeth Barrett Browning", 1806, "1806", "1861", "Browning, Elizabeth Barrett"),
 ("Tennyson", "Alfred Tennyson", 1809, "1809", "1892", "Tennyson, Alfred Tennyson"),
 ("Browning (Robert)", "Robert Browning", 1812, "1812", "1889", "Browning, Robert"),
 ("Longfellow", "Henry Wadsworth Longfellow", 1807, "1807", "1882", "Longfellow, Henry Wadsworth"),
 ("Whittier", "John Greenleaf Whittier", 1807, "1807", "1892", "Whittier, John Greenleaf"),
 ("Whitman", "Walt Whitman", 1819, "1819", "1892", "Whitman, Walt"),
 ("Dickinson", "Emily Dickinson", 1830, "1830", "1886", "Dickinson, Emily"),
 ("Arnold", "Matthew Arnold", 1822, "1822", "1888", "Arnold, Matthew"),
 ("Rossetti", "Christina Rossetti", 1830, "1830", "1894", "Rossetti, Christina Georgina"),
 ("Swinburne", "Algernon Charles Swinburne", 1837, "1837", "1909", "Swinburne, Algernon Charles"),
 ("Hopkins", "Gerard Manley Hopkins", 1844, "1844", "1889", "Hopkins, Gerard Manley"),
 ("Housman", "A. E. Housman", 1859, "1859", "1936", "Housman, A. E."),
 ("Yeats", "W. B. Yeats", 1865, "1865", "1939", "Yeats, W. B."),
 ("Robinson", "Edwin Arlington Robinson", 1869, "1869", "1935", "Robinson, Edwin Arlington"),
 ("Masters", "Edgar Lee Masters", 1868, "1868", "1950", "Masters, Edgar Lee"),
 ("Frost", "Robert Frost", 1874, "1874", "1963", "Frost, Robert"),
 ("Brooke", "Rupert Brooke", 1887, "1887", "1915", "Brooke, Rupert"),
 ("Owen", "Wilfred Owen", 1893, "1893", "1918", "Owen, Wilfred"),
 ("Sassoon", "Siegfried Sassoon", 1886, "1886", "1967", "Sassoon, Siegfried"),
 ("Thomas", "Edward Thomas", 1878, "1878", "1917", "Thomas, Edward"),
 ("Eliot (T. S.)", "T. S. Eliot", 1888, "1888", "1965", "Eliot, T. S."),
 ("H. D.", "H. D. (Hilda Doolittle)", 1886, "1886", "1961", "H. D. (Hilda Doolittle)"),
 ("Lowell", "Amy Lowell", 1874, "1874", "1925", "Lowell, Amy"),
 ("Teasdale", "Sara Teasdale", 1884, "1884", "1933", "Teasdale, Sara"),
 ("Millay", "Edna St. Vincent Millay", 1892, "1892", "1950", "Millay, Edna St. Vincent"),
 ("Stevens", "Wallace Stevens", 1879, "1879", "1955", "Stevens, Wallace"),
 ("Williams", "William Carlos Williams", 1883, "1883", "1963", "Williams, William Carlos"),
 ("Moore", "Marianne Moore", 1887, "1887", "1972", "Moore, Marianne"),
 ("McKay", "Claude McKay", 1889, "1889 or 1890", "1948", "McKay, Claude"),
 ("Johnson (James Weldon)", "James Weldon Johnson", 1871, "1871", "1938", "Johnson, James Weldon"),
 ("Hughes", "Langston Hughes", 1901, "1901", "1967", "Hughes, Langston"),
 ("Cullen", "Countee Cullen", 1903, "1903", "1946", "Cullen, Countee"),
 ("Bacon", "Francis Bacon", 1561, "1561", "1626", "Bacon, Francis"),
 ("Johnson (Samuel)", "Samuel Johnson", 1709, "1709", "1784", "Johnson, Samuel"),
 ("Hume", "David Hume", 1711, "1711", "1776", "Hume, David"),
 ("Lamb", "Charles Lamb", 1775, "1775", "1834", "Lamb, Charles"),
 ("Hazlitt", "William Hazlitt", 1778, "1778", "1830", "Hazlitt, William"),
 ("Emerson", "Ralph Waldo Emerson", 1803, "1803", "1882", "Emerson, Ralph Waldo"),
 ("Thoreau", "Henry David Thoreau", 1817, "1817", "1862", "Thoreau, Henry David"),
 ("Macaulay", "Thomas Babington Macaulay", 1800, "1800", "1859", "Macaulay, Thomas Babington"),
 ("Pater", "Walter Pater", 1839, "1839", "1894", "Pater, Walter"),
 ("Meynell", "Alice Meynell", 1847, "1847", "1922", "Meynell, Alice"),
 ("Repplier", "Agnes Repplier", 1855, "1855", "1950", "Repplier, Agnes"),
 ("Beerbohm", "Max Beerbohm", 1872, "1872", "1956", "Beerbohm, Max"),
 ("Du Bois", "W. E. B. Du Bois", 1868, "1868", "1963", "Du Bois, W. E. B."),
 ("Mencken", "H. L. Mencken", 1880, "1880", "1956", "Mencken, H. L."),
]
import csv as _csv, re as _re
_cat = {}
for _r in _csv.DictReader(open('/home/user/guess-the-author/build/pg_catalog.csv', encoding='utf-8')):
    _cat[_r['Text#']] = _r['Authors']
def _gname(sub):
    for v in _cat.values():
        for part in v.split('; '):
            if part.startswith(sub):
                return _re.sub(r"\s*\[[^\]]*\]$", "", part)
    return ""
_used = {w[0] for w in NEW} if NEW else set()
AUTHORS = [(k, "a" + _re.sub(r"[^a-z]", "", k.lower()), d, str(b), bd, dd, _gname(sub), "")
           for k, d, b, bd, dd, sub in _A if k in _used]
