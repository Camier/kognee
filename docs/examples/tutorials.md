---
source: https://docs.cognee.ai/examples/tutorials
---

# Tutorials

## Getting Started with Cognee

## From Data to Interactive Memory: End-to-end tutorial with nodesets, ontologies, memify, graph visualization, and feedback system using a coding assistant example

Cognee gives you the tools to build smarter AI agents with context-aware memory. Use it to create a queryable knowledge graph powered by embeddings from your data. When retrieving data, your agent can reach up to 92.5% accuracy.

---

## What You'll Learn

In this tutorial, you'll:
- Organize memory with nodesets and apply filters during retrieval
- Define your data model using ontology support
- Enhance memory with contextual enrichment layers
- Visualize your graph with graph visualization to explore stored knowledge
- Search smarter by combining vector similarity with graph traversal
- Refine results through interactive search and feedback

---

## Example Use Case

In this example, you will use a Cognee-powered Coding Assistant to get context-aware coding help. You can open this example on a Google Colab Notebook and run the steps shown below to build your cognee memory interactively.

---

## Prerequisites

- OpenAI API key (or another supported LLM provider)

> Cognee defaults to gpt-5-mini when using OpenAI, but you can configure the provider and model. Note that the OpenAI free tier does not satisfy the rate limit requirements. Please refer to our LLM providers documentation to use another provider.

---

## Setup

First, let's set up the environment and import necessary modules.

### Utility Functions Setup

Create a utility class to handle file downloads and visualization helpers:

```python
class NotebookUtils:
    """Utility class for cognee demo - helper methods to keep the main notebook clean and focused."""
    
    def __init__(self):
        """Initialize the NotebookUtils with default configurations."""
        self.artifacts_dir = None
        self.assets_config = self._initialize_assets_config()
    
    def _initialize_assets_config(self) -> Dict[str, Tuple[str, str]]:
        """Initialize configuration mapping for remote assets to download from cognee repository."""
        return {
            "human_agent_conversations": (
                "/content/copilot_conversations.json",
                "https://raw.githubusercontent.com/topoteretes/cognee/main/notebooks/data/copilot_conversations.json",
            ),
            "python_zen_principles": (
                "/content/zen_principles.md",
                "https://raw.githubusercontent.com/topoteretes/cognee/main/notebooks/data/zen_principles.md",
            ),
            "ontology": (
                "/content/basic_ontology.owl",
                "https://raw.githubusercontent.com/topoteretes/cognee/main/examples/python/ontology_input_example/basic_ontology.owl",
            ),
        }
    
    def download_remote_file_if_not_exists(self, local_path: str, remote_url: str) -> str:
        """Download remote file if it doesn't exist locally to avoid unnecessary re-downloads."""
        file_path = Path(local_path)
        if not file_path.exists():
            file_path.parent.mkdir(parents=True, exist_ok=True)
            urllib.request.urlretrieve(remote_url, file_path)
            print(f"Downloaded: {file_path.name}")
        else:
            print(f"File already exists: {file_path.name}")
        return str(file_path)
    
    def load_json_file_content(self, file_path: str) -> Dict[str, Any]:
        """Load and parse JSON file content into a Python dictionary."""
        with open(file_path, "r", encoding="utf-8") as file:
            return json.load(file)
    
    def load_text_file_content(self, file_path: str) -> str:
        """Load and return raw text content from a text file."""
        with open(file_path, "r", encoding="utf-8") as file:
            return file.read()
    
    def preview_json_structure(self, json_data: Dict[str, Any], max_keys: int = 3) -> None:
        """Display formatted preview of JSON data structure and sample content."""
        print("JSON Structure Preview:")
        pprint.pp(list(json_data.keys())[:max_keys])
        if "conversations" in json_data and json_data["conversations"]:
            print("Sample conversation:")
            pprint.pp(json_data["conversations"][0])
    
    def preview_text_content(self, text_content: str, max_chars: int = 200) -> None:
        """Display formatted preview of text content to show its format."""
        print("Text Content Preview:")
        print(text_content[:max_chars])
        if len(text_content) > max_chars:
            print(f"... (truncated, total length: {len(text_content)} characters)")
    
    def create_notebook_artifacts_directory(self, dir_name: str = "artifacts") -> Path:
        """Create and return artifacts directory for storing notebook outputs like graph visualizations."""
        notebook_dir = Path.cwd()
        self.artifacts_dir = notebook_dir / dir_name
        self.artifacts_dir.mkdir(exist_ok=True)
        print(f"Artifacts directory created/verified at: {self.artifacts_dir}")
        return self.artifacts_dir
    
    def download_remote_assets(self) -> Dict[str, str]:
        """Download all remote assets from cognee repository and return their local file paths."""
        downloaded_assets = {}
        
        print("Downloading remote assets...")
        print("-" * 40)
        
        for asset_name, (local_path, remote_url) in self.assets_config.items():
            downloaded_assets[asset_name] = self.download_remote_file_if_not_exists(
                local_path, remote_url
            )
        
        print("-" * 40)
        print(f"Successfully processed {len(downloaded_assets)} assets")
        return downloaded_assets
    
    def preview_downloaded_assets(self, asset_paths: Dict[str, str]) -> None:
        """Display comprehensive preview of all downloaded assets."""
        print("=== ASSET PREVIEWS ===\n")
        
        # Preview JSON files
        for asset_name, file_path in asset_paths.items():
            if file_path.endswith('.json'):
                print(f"--- {asset_name.upper()} ---")
                json_data = self.load_json_file_content(file_path)
                self.preview_json_structure(json_data)
                print()
        
        # Preview text files
        for asset_name, file_path in asset_paths.items():
            if file_path.endswith(('.md', '.txt')):
                print(f"--- {asset_name.upper()} ---")
                text_content = self.load_text_file_content(file_path)
                self.preview_text_content(text_content)
                print()
        
        # Preview OWL files
        for asset_name, file_path in asset_paths.items():
            if file_path.endswith('.owl'):
                print(f"--- {asset_name.upper()} ---")
                print(f"OWL ontology file: {Path(file_path).name}")
                text_content = self.load_text_file_content(file_path)
                self.preview_text_content(text_content, max_chars=300)
                print()

# Initialize the utility class
utils = NotebookUtils()
```

Install Cognee using pip:

```bash
!pip install cognee==0.3.4
```

```python
# Create artifacts directory for storing visualization outputs
artifacts_path = utils.create_notebook_artifacts_directory()

import cognee
```

---

## Create Sample Data to Ingest into Memory

In this example, we'll use a Python developer scenario. The data sources we'll ingest into Cognee include:
- A short introduction about the developer (developer_intro)
- A conversation between the developer and a coding agent (human_agent_conversations)
- The Zen of Python principles (python_zen_principles)
- A basic ontology file with structured data about common technologies (ontology)

### Prepare the Sample Data

```python
# Define the developer introduction to simulate personal context
developer_intro = (
    "Hi, I'm an AI/Backend engineer. "
    "I build FastAPI services with Pydantic, heavy asyncio/aiohttp pipelines, "
    "and production testing via pytest-asyncio. "
    "I've shipped low-latency APIs on AWS, Azure, and GoogleCloud."
)

# Download additional datasets from the Cognee repository
asset_paths = utils.download_remote_assets()
human_agent_conversations = asset_paths["human_agent_conversations"]
python_zen_principles = asset_paths["python_zen_principles"]
ontology_path = asset_paths["ontology"]
```

The download_remote_assets() function:
- Handles multiple file types (JSON, Markdown, ontology)
- Creates the required folders automatically
- Prevents redundant downloads

### Review the Structure and Content of Downloaded Data

Next, let's inspect the data we just downloaded.
Use preview_downloaded_assets() to quickly summarize and preview each file's structure and contents before Cognee processes them.

```python
# Preview each file's structure and contents
utils.preview_downloaded_assets(asset_paths)
```

---

## Reset Memory and Add Structured Data

Start by resetting Cognee's memory using prune() to ensure a clean, reproducible run.
Then, use add() to load your data into dedicated node sets for organized memory management.

```python
await cognee.prune.prune_data()
await cognee.prune.prune_system(metadata=True)

await cognee.add(developer_intro, node_set=["developer_data"])
await cognee.add(human_agent_conversations, node_set=["developer_data"])
await cognee.add(python_zen_principles, node_set=["principles_data"])
```

---

## Configure the Ontology and Build a Knowledge Graph

Set the ontology file path, then run cognify() to transform all data into a knowledge graph backed by embeddings.
Cognee automatically loads the ontology configuration from the ONTOLOGY_FILE_PATH environment variable.

```python
# Configure ontology file path for structured data processing
os.environ["ONTOLOGY_FILE_PATH"] = ontology_path

# Transform all data into a knowledge graph backed by embeddings
await cognee.cognify()
```

---

## Visualize and Inspect the Graph Before and After Enrichment

Generate HTML visualizations of your knowledge graph to see how Cognee processed the data. First, visualize the initial graph structure. Then, use memify() to enhance the knowledge graph adding deeper semantic connections and improves relationships between concepts. Finally, generate a second visualization to compare the enriched graph.

```python
# Generate initial graph visualization showing nodesets and ontology structure
initial_graph_visualization_path = str(artifacts_path / "graph_visualization_nodesets_and_ontology.html")
await cognee.visualize_graph(initial_graph_visualization_path)

# Enhance the knowledge graph with memory consolidation for improved connections
await cognee.memify()

# Generate second graph visualization after memory enhancement
enhanced_graph_visualization_path = str(artifacts_path / "graph_visualization_after_memify.html")
await cognee.visualize_graph(enhanced_graph_visualization_path)
```

The generated HTML files can be opened in your browser to explore and inspect the graph structure.

---

## Query Cognee Memory with Natural Language

Run cross-document searches to connect information across multiple data sources.
Then, perform filtered searches within specific node sets to focus on targeted context.

```python
# Cross-document knowledge retrieval from multiple data sources
results = await cognee.search(
    query_text="How does my AsyncWebScraper implementation align with Python's design principles?",
    query_type=cognee.SearchType.GRAPH_COMPLETION,
)
print("Python Pattern Analysis:", results)

# Filtered search using NodeSet to query only specific subsets of memory
from cognee.modules.engine.models.node_set import NodeSet

results = await cognee.search(
    query_text="How should variables be named?",
    query_type=cognee.SearchType.GRAPH_COMPLETION,
    node_type=NodeSet,
    node_name=["principles_data"],
)
print("Filtered search result:", results)
```

---

## Provide Feedback on Search Answers

Feedback is stored in the session cache, not in the graph. Run searches with a session_id, then use cognee.session.get_session to get the qa_id of the entry you want to rate, and cognee.session.add_feedback to attach a score or comment. See Sessions and Feedback System for details.

```python
# After one or more searches with session_id="my_session"
entries = await cognee.session.get_session(session_id="my_session", last_n=5)
latest = entries[-1]
await cognee.session.add_feedback(
    session_id="my_session",
    qa_id=latest.qa_id,
    feedback_text="Helpful",
    feedback_score=5,
)
```

---

## Visualize the Graph

Generate a final visualization of the knowledge graph.

```python
feedback_enhanced_graph_visualization_path = str(
    artifacts_path / "graph_visualization_after_feedback.html"
)

await cognee.visualize_graph(feedback_enhanced_graph_visualization_path)
```

---

## Next Steps

**JOIN THE COMMUNITY**

Cognee Discord
Join over 1,000 builders to ask questions and share insights.

**EXPLORE EXAMPLES**

GitHub Repository
Star our repo ⭐ and try additional examples to deepen your knowledge.
