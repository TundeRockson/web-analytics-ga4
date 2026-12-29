-- Runs one day past the as-of date for sessions that cross midnight.

with

days as (

    select range::date as date_day
    from range(date '2024-07-01', {{ as_of_date() }} + interval 2 day, interval 1 day)

),

final as (

    select
        date_day,
        {{ fiscal_year('date_day') }} as fiscal_year
    from days

)

select * from final
