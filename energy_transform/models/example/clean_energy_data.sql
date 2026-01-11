{{ config(materialized='table') }}

with raw_data as (
    -- Read from the source defined in schema.yml
    select * from {{ source('staging', 'energy_raw') }}
)

select
    -- Convert string timestamp to actual timestamp object
    timestamp::timestamp as timestamp,
    
    -- Ensure consumption is a float
    consumption_mwh::float as consumption_mwh

from raw_data

-- Filter out bad data: No empty rows and No negative energy
where consumption_mwh is not null 
  and consumption_mwh >= 0