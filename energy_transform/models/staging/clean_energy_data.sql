{{ config(materialized='table') }}

with raw_data as (
    -- Read from the source defined in schema.yml
    select * from {{ source('staging', 'energy_raw') }}
)

select
    -- Convert string timestamp to actual timestamp object.
    -- DST edge note: fetch_energy_data.py writes naive UTC timestamps, so ::timestamp
    -- preserves all hours. Passing local times without a zone, or text with offsets,
    -- into this naive cast would collapse the repeated 02:00 fall-back hour into a
    -- duplicate and fail the schema.yml unique test loudly.
    timestamp::timestamp as timestamp,
    
    -- Ensure consumption is a float
    consumption_mwh::float as consumption_mwh

from raw_data

-- Filter out bad data: No empty rows and No negative energy
where consumption_mwh is not null 
  and consumption_mwh >= 0