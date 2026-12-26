PREFIX :     <http://example.org/rail#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>

# Older records give a name with :name. Everything else reads rdfs:label.
WITH <http://example.org/rail/data>
DELETE { ?thing :name ?name }
INSERT { ?thing rdfs:label ?name }
WHERE  { ?thing :name ?name }
