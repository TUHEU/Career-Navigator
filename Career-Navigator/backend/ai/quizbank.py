"""Multiple-choice question bank used to verify skills. (question, [options], index_of_correct_option)"""
BANK: dict[str, list[tuple[str, list[str], int]]] = {
    "Python": [
        ("What does `len([1, 2, 3])` return?", ["2", "3", "4", "An error"], 1),
        ("Which structure is immutable?", ["list", "dict", "tuple", "set"], 2),
        ("What is the output of `print(type({}))`?", ["<class 'list'>", "<class 'dict'>", "<class 'set'>", "<class 'tuple'>"], 1),
        ("Which keyword defines a function?", ["func", "define", "def", "lambda only"], 2),
        ("What does `[x * 2 for x in range(3)]` produce?", ["[0, 2, 4]", "[2, 4, 6]", "[0, 1, 2]", "[1, 2, 3]"], 0),
    ],
    "SQL": [
        ("Which clause filters rows BEFORE grouping?", ["HAVING", "WHERE", "ORDER BY", "LIMIT"], 1),
        ("Which JOIN returns only rows with matches in both tables?", ["LEFT JOIN", "RIGHT JOIN", "INNER JOIN", "FULL JOIN"], 2),
        ("What does `SELECT COUNT(*) FROM t` return?", ["The number of columns", "The number of rows", "The first row", "The sum of values"], 1),
        ("Which statement removes rows from a table?", ["DROP", "REMOVE", "DELETE", "TRUNCATE COLUMN"], 2),
        ("A PRIMARY KEY must be…", ["Unique and not null", "Only numeric", "Always auto-generated text", "Nullable"], 0),
    ],
    "JavaScript": [
        ("What does `typeof null` return?", ["'null'", "'object'", "'undefined'", "'number'"], 1),
        ("Which keyword declares a block-scoped constant?", ["var", "let", "const", "static"], 2),
        ("What is `[1, 2, 3].map(x => x * 2)`?", ["[2, 4, 6]", "[1, 2, 3]", "6", "undefined"], 0),
        ("What does `===` do?", ["Assigns a value", "Compares value and type", "Compares only value", "Checks reference only"], 1),
        ("Which method adds an item to the end of an array?", ["push", "pop", "shift", "unshift"], 0),
    ],
    "React": [
        ("Which hook stores local component state?", ["useEffect", "useState", "useMemo", "useRef only"], 1),
        ("What must a list of rendered elements have for stable updates?", ["A unique key", "An id attribute", "A className", "A ref"], 0),
        ("When does `useEffect(() => {...}, [])` run?", ["On every render", "Once after the first render", "Never", "Before render"], 1),
        ("How does a parent give data to a child component?", ["Props", "Global variables only", "CSS", "setState of child"], 0),
        ("JSX is…", ["A database", "A syntax extension that looks like HTML in JavaScript", "A CSS framework", "A test runner"], 1),
    ],
    "Git": [
        ("Which command creates a new commit from staged changes?", ["git push", "git commit", "git add", "git clone"], 1),
        ("Which command downloads a remote repository?", ["git clone", "git init", "git fetch only", "git branch"], 0),
        ("What does `git status` show?", ["The remote URL", "The state of the working tree and staging area", "The commit author list", "Nothing"], 1),
        ("How do you create and switch to a new branch?", ["git checkout -b name", "git branch -d name", "git merge name", "git new name"], 0),
        ("What is a merge conflict?", ["A network error", "Two changes touch the same lines and Git cannot decide", "A deleted repository", "A slow push"], 1),
    ],
    "Docker": [
        ("What is a Docker image?", ["A running process", "A read-only template used to create containers", "A virtual machine disk", "A network"], 1),
        ("Which command lists running containers?", ["docker images", "docker ps", "docker run", "docker build"], 1),
        ("Which file describes how to build an image?", ["docker.json", "Dockerfile", "compose.exe", "image.txt"], 1),
        ("What does `-p 8080:80` do in `docker run`?", ["Sets memory limits", "Maps host port 8080 to container port 80", "Pulls an image", "Names the container"], 1),
        ("What is Docker Compose used for?", ["Defining and running multi-container apps", "Compiling code", "Editing images", "Monitoring CPU"], 0),
    ],
    "HTML & CSS": [
        ("Which HTML tag is used for the largest heading?", ["<h6>", "<head>", "<h1>", "<title>"], 2),
        ("Which CSS property changes text colour?", ["font-color", "color", "text-style", "foreground"], 1),
        ("What does `display: flex` enable?", ["A flexible box layout", "Hiding the element", "Animations", "Print styles"], 0),
        ("Which unit is relative to the viewport width?", ["px", "em", "vw", "pt"], 2),
        ("Which tag creates a hyperlink?", ["<link>", "<a>", "<href>", "<url>"], 1),
    ],
    "Linux": [
        ("Which command lists files in a directory?", ["ls", "cd", "pwd", "rm"], 0),
        ("What does `chmod +x script.sh` do?", ["Deletes the file", "Makes the file executable", "Copies the file", "Renames the file"], 1),
        ("Which command shows the current directory?", ["whoami", "pwd", "echo", "uname"], 1),
        ("What does `grep error log.txt` do?", ["Prints lines containing 'error'", "Deletes 'error'", "Counts files", "Edits the file"], 0),
        ("Which command shows running processes interactively?", ["top", "cat", "touch", "mkdir"], 0),
    ],
}
