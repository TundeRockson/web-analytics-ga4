-- A session that arrived with a source keeps it; only direct sessions can be credited to an earlier one.
-- Returns sessions where that breaks.

select attribution.session_key
from {{ ref('int_ga4__session_attribution') }} as attribution
inner join {{ ref('int_ga4__sessions') }} as sessions
    on sessions.session_key = attribution.session_key
where (not attribution.arrived_direct and attribution.source != sessions.session_source)
   or (attribution.is_credited_to_earlier_source and attribution.source = '(direct)')
