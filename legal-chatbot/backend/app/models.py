from dataclasses import asdict, dataclass, field


@dataclass
class Section:
    """One section of an Act (or one Article of the Constitution)."""

    act_id: str
    act_name: str
    unit: str  # "Section" or "Article"
    number: str
    title: str
    text: str
    page: int
    source_url: str

    @property
    def id(self) -> str:
        return f"{self.act_id}:{self.number}"

    @property
    def label(self) -> str:
        return f"{self.act_name}, {self.unit} {self.number}"


@dataclass
class Chunk:
    """A searchable piece of a section. Long sections make several chunks."""

    section_id: str
    index: int
    start_word: int
    text: str

    @property
    def id(self) -> str:
        return f"{self.section_id}#{self.index}"


@dataclass
class Source:
    """What the user sees as a citation, and what the model gets as evidence."""

    n: int
    section_id: str
    label: str
    title: str
    text: str
    source_url: str

    def as_dict(self) -> dict:
        return asdict(self)


@dataclass
class Retrieval:
    """Search result. When confident is False, the bot says it doesn't know."""

    sources: list[Source] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    confident: bool = False
