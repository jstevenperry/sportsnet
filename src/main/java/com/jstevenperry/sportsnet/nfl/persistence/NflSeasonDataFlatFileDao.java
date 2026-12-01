/*
 * Copyright © 2021 J. Steven Perry
 * All rights reserved.
 */

package com.jstevenperry.sportsnet.nfl.persistence;

import com.jstevenperry.sportsnet.framework.model.ResourceType;
import com.jstevenperry.sportsnet.framework.persistence.AbstractSeasonDataCsvDao;
import com.jstevenperry.sportsnet.framework.persistence.FileProcessor;
import com.jstevenperry.sportsnet.nfl.config.NflNetworkUtils;
import com.jstevenperry.sportsnet.nfl.config.SportsnetProperties;
import com.jstevenperry.sportsnet.nfl.model.NflSeasonData;
import com.jstevenperry.sportsnet.nfl.util.NflUtils;
import org.apache.commons.lang3.StringUtils;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

/**
 * Processes NFL season data from the various CSV files that are supported by
 * the NFL implementation of sportsnet.
 * <p>
 * TODO: Rename this class to NflSeasonDataCsvDao
 */
public class NflSeasonDataFlatFileDao extends AbstractSeasonDataCsvDao<NflSeasonData> {

    private static final Logger log = LoggerFactory.getLogger(NflSeasonDataFlatFileDao.class);
    private final NflNetworkUtils nflNetworkUtils;
    private final SportsnetProperties sportsnetProperties;

    public NflSeasonDataFlatFileDao(final NflNetworkUtils nflNetworkUtils, final SportsnetProperties sportsnetProperties) {
        super(nflNetworkUtils);
        this.nflNetworkUtils = nflNetworkUtils;
        this.sportsnetProperties = sportsnetProperties;
    }

    @Override
    public List<NflSeasonData> fetchAllByYear(final Integer year) {
        long startTime = System.currentTimeMillis();
        Map<String, NflSeasonData> teamSeasonDataMap = getSeasonDataMap(year);
        List<NflSeasonData> ret = teamSeasonDataMap.keySet()
                .stream()
                .sorted(Comparator.comparing(teamName -> teamName)) // Sort by team name for support purposes
                .map(teamSeasonDataMap::get)
                .collect(Collectors.toList());

        if (log.isTraceEnabled()) {
            log.trace("fetchAllByYear({}}): Returning {}} records in {}ms.", year, ret.size(), System.currentTimeMillis() - startTime);
        }
        return ret;
    }

    @Override
    public NflSeasonData fetchByYearAndTeamName(final Integer year, final String teamName) {
        NflSeasonData ret;
        long startTime = System.currentTimeMillis();

        Map<String, NflSeasonData> teamSeasonDataMap = getSeasonDataMap(year);
        ret = teamSeasonDataMap.get(teamName);

        if (log.isDebugEnabled()) {
            log.debug("fetchByYearAndTeamName({}, {}): Returning NflSeasonData: {}", year, teamName, (ret != null) ? ret.getTeamName() : "Team name is null!");
            log.debug("fetchByYearAndTeamName({},{}) finished in {}ms:", year, teamName, System.currentTimeMillis() - startTime);
        }
        return ret;
    }

    @Override
    public Integer getNumberOfInputs() {
        return new NflSeasonData().getNumberOfFields();
    }


    @Override
    protected String[][] getDataFileNames() {
        return new String[][]{
                {"2009", "2009-Team-Offense.csv", "2009-Team-Defense.csv"},
                {"2010", "2010-Team-Offense.csv", "2010-Team-Defense.csv"},
                {"2011", "2011-Team-Offense.csv", "2011-Team-Defense.csv"},
                {"2012", "2012-Team-Offense.csv", "2012-Team-Defense.csv"},
                {"2013", "2013-Team-Offense.csv", "2013-Team-Defense.csv"},
                {"2014", "2014-Team-Offense.csv", "2014-Team-Defense.csv"},
                {"2015", "2015-Team-Offense.csv", "2015-Team-Defense.csv"},
                {"2016", "2016-Team-Offense.csv", "2016-Team-Defense.csv"},
                {"2017", "2017-Team-Offense.csv", "2017-Team-Defense.csv"},
                {"2018", "2018-Team-Offense.csv", "2018-Team-Defense.csv"},
                {"2019", "2019-Team-Offense.csv", "2019-Team-Defense.csv"},
                {"2020", "2020-Team-Offense.csv", "2020-Team-Defense.csv"},
                {"2021", "2021-Team-Offense.csv", "2021-Team-Defense.csv"},
                {"2022", "2022-Team-Offense.csv", "2022-Team-Defense.csv"},
                {"2023", "2023-Team-Offense.csv", "2023-Team-Defense.csv"},
                // TODO: Add 2024-25 Season Data files after regular season ends January 2025
        };
    }

    @Override
    protected int getNumberOfFields() {
        throw new UnsupportedOperationException("getNumberOfFields() is not implemented. Reason = not appropriate for this class.");
    }

    @Override
    protected Map<String, NflSeasonData> loadData(final Map<Integer, Map<String, NflSeasonData>> database, final Integer year) {
        Map<String, NflSeasonData> seasonDataMap = null;
        for (final String[] seasonDataEntry : getDataFileNames()) {
            Integer yearFromFile = Integer.parseInt(seasonDataEntry[0]);
            if (year.equals(yearFromFile)) {
                for (int seasonDataFileIndex = 1; seasonDataFileIndex < seasonDataEntry.length; seasonDataFileIndex++) {
                    String seasonDataFileName = seasonDataEntry[seasonDataFileIndex];
                    String seasonDataFileNameUrl = nflNetworkUtils.computeDataFileUrl(sportsnetProperties, sportsnetProperties.getSportsnetNflUri(), year, seasonDataFileName, ResourceType.SEASON_DATA_FILE);
                    seasonDataMap = database.computeIfAbsent(year, k -> new HashMap<>());
                    switch (seasonDataFileIndex) {
                        case 1 ->  processTeamOffenseFile(year, seasonDataFileNameUrl, seasonDataMap);
                        case 2 -> processTeamDefenseFile(year, seasonDataFileNameUrl, seasonDataMap);
                        default -> {
                            final String errorMessage = String.format("NFL: loadData: Don't understand file index %d", seasonDataFileIndex);
                            log.error(errorMessage);
                            throw new IllegalStateException(errorMessage);
                        }
                    }
                }
                break;
            }
        }
        return seasonDataMap;
    }

    private static NflSeasonData getSeasonDataComputeIfAbsent(final Map<String, NflSeasonData> teamSeasonDataMap, final String teamName) {
        return teamSeasonDataMap.computeIfAbsent(teamName, k -> {
            // Season data not found for this team, create it and set team name (k, the key to the map)
            NflSeasonData nflSeasonData = new NflSeasonData();
            nflSeasonData.setTeamName(k);
            return nflSeasonData;
        });
    }

    private void processTeamOffenseFile(final Integer year, final String seasonDataFileName, final Map<String, NflSeasonData> teamSeasonDataMap) {
        processSeasonDataFile(year, seasonDataFileName, teamSeasonDataMap, new FileProcessor<>() {
            @Override
            public String getRequiredFilenameEnding() {
                return "Team-Offense.csv?resourceType=SEASON_DATA_FILE&year=" + year;
            }

            @Override
            public int getNumberOfFields() {
                return 28;
            }

            @Override
            public NflSeasonData parseAndProcessFileLine(final String[] line, final Map<String, NflSeasonData> teamSeasonDataMap) {
                return parseAndProcessTeamOffenseFileLine(line, teamSeasonDataMap);
            }
        });
    }

    /**
     * Cherry pick the data from the file to get just the data we want. There is lots of duplicated
     * data between the various files, so we don't need to support the duplications. It makes the network
     * sizes larger (more neurons, in particular).
     *
     * @param line              The data from a single line in the season data file
     * @param teamSeasonDataMap The
     * @return The team name -> Season Data map, allows us to lazy compute the team data
     */
    private NflSeasonData parseAndProcessTeamOffenseFileLine(final String[] line, final Map<String, NflSeasonData> teamSeasonDataMap) {
        String teamName = NflUtils.toStandardTeamName(StringUtils.remove(StringUtils.remove(StringUtils.trim(line[1]), '*'), '.'));
        NflSeasonData seasonData = getSeasonDataComputeIfAbsent(teamSeasonDataMap, teamName);
        seasonData.setPointsFor(Integer.parseInt(nice(StringUtils.trim(line[3]))));
        seasonData.setYards(Integer.parseInt(nice(StringUtils.trim(line[4]))));
        seasonData.setPlays(Integer.parseInt(nice(StringUtils.trim(line[5]))));
        seasonData.setYardsPerPlay(Double.parseDouble(nice(StringUtils.trim(line[6]))));
        seasonData.setTurnovers(Integer.parseInt(nice(StringUtils.trim(line[7]))));
        seasonData.setFumblesLost(Integer.parseInt(nice(StringUtils.trim(line[8]))));
        seasonData.setFirstDowns(Integer.parseInt(nice(StringUtils.trim(line[9]))));
        seasonData.setCompletedPasses(Integer.parseInt(nice(StringUtils.trim(line[10]))));
        seasonData.setPassAttempts(Integer.parseInt(nice(StringUtils.trim(line[11]))));
        seasonData.setYdPassing(Integer.parseInt(nice(StringUtils.trim(line[12]))));
        seasonData.setPassingTd(Integer.parseInt(nice(StringUtils.trim(line[13]))));
        seasonData.setInterceptions(Integer.parseInt(nice(StringUtils.trim(line[14]))));
        seasonData.setNetYdPerPassAtt(Double.parseDouble(nice(StringUtils.trim(line[15]))));
        seasonData.setPassing1d(Integer.parseInt(nice(StringUtils.trim(line[16]))));
        seasonData.setRushingAtt(Integer.parseInt(nice(StringUtils.trim(line[17]))));
        seasonData.setRushingYd(Integer.parseInt(nice(StringUtils.trim(line[18]))));
        seasonData.setRushingTd(Integer.parseInt(nice(StringUtils.trim(line[19]))));
        seasonData.setRushingYdPerAtt(Double.parseDouble(nice(StringUtils.trim(line[20]))));
        seasonData.setRushing1d(Integer.parseInt(nice(StringUtils.trim(line[21]))));
        seasonData.setPenalties(Integer.parseInt(nice(StringUtils.trim(line[22]))));
        seasonData.setPenaltyYd(Integer.parseInt(nice(StringUtils.trim(line[23]))));
        seasonData.setFirstDownsByPenalty(Integer.parseInt(nice(StringUtils.trim(line[24]))));
        seasonData.setDriveScorePct(Double.parseDouble(nice(StringUtils.trim(StringUtils.remove(line[25], '%')))));
        seasonData.setDriveOffensiveToPct(Double.parseDouble(nice(StringUtils.trim(StringUtils.remove(line[26], '%')))));
        seasonData.setExpectedPtsByAllOffense(Double.parseDouble(nice(StringUtils.trim(line[27]))));

        return seasonData;
    }

    private void processTeamDefenseFile(final Integer year, final String seasonDataFileName, final Map<String, NflSeasonData> teamSeasonDataMap) {
        processSeasonDataFile(year, seasonDataFileName, teamSeasonDataMap, new FileProcessor<>() {
            @Override
            public String getRequiredFilenameEnding() {
                return "Team-Defense.csv?resourceType=SEASON_DATA_FILE&year=" + year;
            }

            @Override
            public int getNumberOfFields() {
                return 28;
            }

            @Override
            public NflSeasonData parseAndProcessFileLine(final String[] line, final Map<String, NflSeasonData> teamSeasonDataMap) {
                return parseAndProcessTeamDefenseFileLine(line, teamSeasonDataMap);
            }
        });
    }

    /**
     * Cherry pick the data from the file to get just the data we want. There is lots of duplicated
     * data between the various files, so we don't need to support the duplications. It makes the network
     * sizes larger (more neurons, in particular).
     *
     * @param line              The data from a single line in the season data file
     * @param teamSeasonDataMap The
     * @return The team name -> Season Data map, allows us to lazy compute the team data
     */
    private NflSeasonData parseAndProcessTeamDefenseFileLine(final String[] line, final Map<String, NflSeasonData> teamSeasonDataMap) {
        String teamName = NflUtils.toStandardTeamName(StringUtils.remove(StringUtils.remove(StringUtils.trim(line[1]), '*'), '.'));
        NflSeasonData seasonData = getSeasonDataComputeIfAbsent(teamSeasonDataMap, teamName);
        seasonData.setPointsAgainst(Integer.parseInt(nice(StringUtils.trim(line[3]))));
        seasonData.setYardsAgainst(Integer.parseInt(nice(StringUtils.trim(line[4]))));
        seasonData.setPlaysAgainst(Integer.parseInt(nice(StringUtils.trim(line[5]))));
        seasonData.setYardsPerPlayAgainst(Double.parseDouble(nice(StringUtils.trim(line[6]))));
        seasonData.setTakeaways(Integer.parseInt(nice(StringUtils.trim(line[7]))));
        seasonData.setFirstDownsAgaint(Integer.parseInt(nice(StringUtils.trim(line[9]))));
        seasonData.setCompletedPassesAgainst(Integer.parseInt(nice(StringUtils.trim(line[10]))));
        seasonData.setYdPassingAgainst(Integer.parseInt(nice(StringUtils.trim(line[12]))));
        seasonData.setPassingTdAgainst(Integer.parseInt(nice(StringUtils.trim(line[13]))));
        seasonData.setPicks(Integer.parseInt(nice(StringUtils.trim(line[14]))));
        seasonData.setNetYdPerPassAttAgainst(Double.parseDouble(nice(StringUtils.trim(line[15]))));
        seasonData.setPassing1dAgainst(Integer.parseInt(nice(StringUtils.trim(line[16]))));
        seasonData.setRushingYdPerAttAgainst(Integer.parseInt(nice(StringUtils.trim(line[17]))));
        seasonData.setRushingYdAgainst(Integer.parseInt(nice(StringUtils.trim(line[18]))));
        seasonData.setRushingTdAgainst(Integer.parseInt(nice(StringUtils.trim(line[19]))));
        seasonData.setRushingYdPerAttAgainst(Double.parseDouble(nice(StringUtils.trim(line[20]))));
        seasonData.setRushing1dAgainst(Integer.parseInt(nice(StringUtils.trim(line[21]))));
        seasonData.setPenaltiesAgainst(Integer.parseInt(nice(StringUtils.trim(line[22]))));
        seasonData.setPenaltyYdAgainst(Integer.parseInt(nice(StringUtils.trim(line[23]))));
        seasonData.setFirstDownsByPenaltyAgainst(Integer.parseInt(nice(StringUtils.trim(line[24]))));
        seasonData.setDriveScorePctAgainst(Double.parseDouble(nice(StringUtils.trim(StringUtils.remove(line[25], '%')))));
        seasonData.setDriveOffensiveToPctAgainst(Double.parseDouble(nice(StringUtils.trim(StringUtils.remove(line[26], '%')))));
        seasonData.setExpectedPtsByAllDefense(Double.parseDouble(nice(StringUtils.trim(line[27]))));

        return seasonData;
    }

}
