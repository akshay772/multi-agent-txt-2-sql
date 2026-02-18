"""
Ambiguity Resolver for Text-to-SQL Agent
Uses RAG-based KPI matching to detect and resolve vague queries
Now using OpenAI embeddings for semantic similarity instead of TF-IDF
"""

from typing import Any, Dict, List, Tuple

import numpy as np

from dotenv import load_dotenv
from embedding_service import get_embedding_service
from kpi_dictionary import KPI_DICTIONARY
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI


load_dotenv()

# Initialize LLM for ambiguity detection
ambiguity_llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.0)


class AmbiguityResolver:
    """Detects ambiguous queries and suggests clarifications using KPI matching with semantic embeddings"""

    def __init__(self):
        self.kpi_dictionary = KPI_DICTIONARY
        self.embedding_service = get_embedding_service()
        self._build_kpi_corpus()

    def _build_kpi_corpus(self):
        """Build corpus of KPI descriptions and generate embeddings for similarity matching"""
        self.kpi_keys = []
        self.kpi_texts = []

        for kpi_key, kpi_data in self.kpi_dictionary.items():
            self.kpi_keys.append(kpi_key)

            # Combine name, definition, related terms for matching
            text = (
                f"Name of the KPI is : {kpi_data['name']} \n"
                f"Definition of the KPI : {kpi_data['definition']} \n"
                f"KPI is related by terms like {' '.join(kpi_data['related_terms'])} \n"
                f"Example questions include: {' '.join(kpi_data['example_questions'])}"
            )
            self.kpi_texts.append(text)

        # Generate embeddings for all KPIs using OpenAI
        print(
            f"🔄 Generating embeddings for {len(self.kpi_texts)} KPIs using OpenAI text-embedding-3-small..."
        )
        self.kpi_embeddings = self.embedding_service.embed_batch(
            self.kpi_texts
        )
        print(
            f"✅ KPI embeddings ready (dimension: {len(self.kpi_embeddings[0])})"
        )

    def _get_kpi_summary(self) -> str:
        """Generate a compact summary of available KPIs for the prompt"""
        summary_lines = []
        for kpi_data in self.kpi_dictionary.values():
            summary_lines.append(
                f"- {kpi_data['name']}: {kpi_data['definition']}"
            )
        return "\n".join(summary_lines)

    def detect_ambiguity(
        self, query: str, best_kpi_match_score: float = 0.0
    ) -> Dict[str, Any]:
        """
        Detect if a query is ambiguous using LLM with KPI context
        Returns: {
            'is_ambiguous': bool,
            'reason': str,
            'ambiguity_type': str  # 'out_of_domain', 'vague', 'multiple_metrics', 'unclear_intent', 'clear'
        }
        """
        # Build KPI summary for context
        kpi_summary = self._get_kpi_summary()

        detection_prompt = ChatPromptTemplate.from_messages(
            [
                (
                    "system",
                    """You are an expert at detecting ambiguous or out-of-domain questions for a lead generation analytics platform.

**AVAILABLE KPIs in this system:**
{kpi_summary}

**IMPORTANT:** This system can ONLY answer questions about the KPIs listed above. It has NO data about cricket, sports, weather, general knowledge, or any other domain.

Analyze the user's question and determine if it is:
1. OUT_OF_DOMAIN - Question is NOT related to any of the available KPIs above (e.g., "runs scored by Sachin", "weather today", "stock prices", "capital of France")
2. VAGUE - Related to lead generation but too general, lacks specific metrics (e.g., "How are we doing?", "Show me performance")
3. MULTIPLE_METRICS - Could refer to multiple different KPIs (e.g., "What's our rate?" - could be return rate, pending rate, etc.)
4. UNCLEAR_INTENT - Purpose is not clear (e.g., "Tell me about campaigns" - what aspect?)
5. CLEAR - Question is specific and clearly maps to one of the available KPIs

The best semantic match score to our KPIs is: {match_score:.2f} (scale 0-1, where >0.4 indicates likely in-domain)

Respond in JSON format:
{{
    "is_ambiguous": true/false,
    "ambiguity_type": "out_of_domain|vague|multiple_metrics|unclear_intent|clear",
    "reason": "brief explanation"
}}""",
                ),
                ("human", "User Question: {query}"),
            ]
        )

        chain = detection_prompt | ambiguity_llm
        response = chain.invoke(
            {
                "query": query,
                "kpi_summary": kpi_summary,
                "match_score": best_kpi_match_score,
            }
        )

        try:
            import json

            result = json.loads(response.content)
            return result
        except:
            # Fallback if JSON parsing fails
            return {
                "is_ambiguous": False,
                "ambiguity_type": "clear",
                "reason": "Unable to parse ambiguity check",
            }

    def match_kpis_to_query(
        self, query: str, top_k: int = 5, match_threshold: float = 0.3
    ) -> List[Tuple[str, Dict, float]]:
        """
        Use RAG with semantic embeddings to find most relevant KPIs for a query
        Returns: List of (kpi_key, kpi_data, similarity_score)
        """
        # Generate embedding for query
        query_embedding = self.embedding_service.embed_query(query)

        # Calculate cosine similarity with all KPI embeddings
        similarities = []
        for kpi_embedding in self.kpi_embeddings:
            similarity = self.embedding_service.cosine_similarity(
                query_embedding, kpi_embedding
            )
            similarities.append(similarity)

        similarities = np.array(similarities)

        # Get top K matches
        top_indices = np.argsort(similarities)[::-1][:top_k]

        matches = []
        for idx in top_indices:
            # Increased threshold for semantic similarity (0.3 instead of 0.1)
            if similarities[idx] > match_threshold:
                kpi_key = self.kpi_keys[idx]
                kpi_data = self.kpi_dictionary[kpi_key]
                matches.append((kpi_key, kpi_data, float(similarities[idx])))

        return matches

    def generate_clarification_options(
        self,
        query: str,
        matched_kpis: List[Tuple[str, Dict, float]],
        ambiguity_type: str = "",
    ) -> List[Dict[str, str]]:
        """
        Generate clarification options based on matched KPIs or random KPIs for out-of-domain queries
        Returns: List of {'reformulated_query': str, 'kpi_name': str, 'description': str}
        """
        import random

        options = []

        # For out_of_domain queries, show random KPI examples to guide the user
        if ambiguity_type == "out_of_domain":
            # Get 3 random KPIs from the dictionary
            all_kpi_keys = list(self.kpi_dictionary.keys())
            random_kpi_keys = random.sample(
                all_kpi_keys, min(3, len(all_kpi_keys))
            )

            for kpi_key in random_kpi_keys:
                kpi_data = self.kpi_dictionary[kpi_key]
                # Pick a random example question from this KPI
                example_question = (
                    random.choice(kpi_data["example_questions"])
                    if kpi_data["example_questions"]
                    else f"Show me {kpi_data['name']}"
                )

                options.append(
                    {
                        "reformulated_query": example_question,
                        "kpi_name": kpi_data["name"],
                        "description": kpi_data["definition"],
                        "similarity_score": 0.0,  # Not relevant for out-of-domain
                    }
                )

            return options

        # For other ambiguity types, use matched KPIs as before
        for kpi_key, kpi_data, score in matched_kpis[:4]:  # Limit to top 4
            # Use first example question or create from definition
            example_question = (
                kpi_data["example_questions"][0]
                if kpi_data["example_questions"]
                else f"Show me {kpi_data['name']}"
            )

            options.append(
                {
                    "reformulated_query": example_question,
                    "kpi_name": kpi_data["name"],
                    "description": kpi_data["definition"],
                    "similarity_score": float(
                        round(score, 3)
                    ),  # Ensure Python float for serialization
                }
            )

        return options

    def resolve_ambiguity(self, query: str) -> Dict[str, Any]:
        """
        Main method to detect ambiguity and provide clarifications
        Returns: {
            'is_ambiguous': bool,
            'reason': str,
            'matched_kpis': List[...],
            'clarification_options': List[...]
        }
        """
        # Step 1a: Match query to relevant KPIs using RAG
        matched_kpis = self.match_kpis_to_query(query, top_k=5)

        # Get best match score (0 if no matches)
        best_match_score = matched_kpis[0][2] if matched_kpis else 0.0

        # Step 1b: Check if any optional params are given in the query
        # Ask user if he wants data for all campaigns or line-items (future tenant_codes)
        # or he has specific one in mind

        # Step 2: Detect ambiguity using LLM with KPI context
        ambiguity_result = self.detect_ambiguity(query, best_match_score)

        if not ambiguity_result["is_ambiguous"] and len(matched_kpis) > 0:
            return {
                "is_ambiguous": False,
                "reason": "Query is clear",
                "matched_kpis": matched_kpis,
                "clarification_options": [],
            }

        # Step 3: Generate clarification options (pass ambiguity_type for out_of_domain handling)
        clarification_options = self.generate_clarification_options(
            query, matched_kpis, ambiguity_result.get("ambiguity_type", "")
        )

        return {
            "is_ambiguous": True,
            "ambiguity_type": ambiguity_result["ambiguity_type"],
            "reason": ambiguity_result["reason"],
            "matched_kpis": matched_kpis,
            "clarification_options": clarification_options,
        }


# Initialize global resolver instance
resolver = AmbiguityResolver()


def check_and_resolve_ambiguity(query: str) -> Dict[str, Any]:
    """
    Convenience function to check and resolve ambiguity
    """
    return resolver.resolve_ambiguity(query)


def format_clarification_prompt(ambiguity_result: Dict[str, Any]) -> str:
    """
    Format a user-friendly clarification prompt
    """
    if not ambiguity_result["is_ambiguous"]:
        return ""

    prompt = f"\n⚠️  Your query is ambiguous: {ambiguity_result['reason']}\n\n"
    prompt += "Did you mean one of these?\n\n"

    for i, option in enumerate(ambiguity_result["clarification_options"], 1):
        prompt += f"{i}. {option['kpi_name']}\n"
        prompt += f"   Query: \"{option['reformulated_query']}\"\n"
        prompt += f"   Description: {option['description']}\n\n"

    prompt += f"{len(ambiguity_result['clarification_options']) + 1}. None of the above (continue with original query)\n"
    prompt += f"{len(ambiguity_result['clarification_options']) + 2}. Enter a different query\n"

    return prompt


# Example usage and testing
if __name__ == "__main__":
    # Test ambiguous queries
    test_queries = [
        "Show me performance",
        "How are we doing?",
        "What's the rate?",
        "Tell me about campaigns",
        "How many leads have been delivered?",  # This should be clear
        "Tell me the runs scored by Sachin",  # This should be out_of_domain
        "What's the weather today?",  # This should be out_of_domain
    ]

    for query in test_queries:
        print(f"\n{'='*60}")
        print(f"Query: {query}")
        print(f"{'='*60}")

        result = check_and_resolve_ambiguity(query)

        if result["is_ambiguous"]:
            print(format_clarification_prompt(result))
        else:
            print("✓ Query is clear. Proceeding with normal flow.")
