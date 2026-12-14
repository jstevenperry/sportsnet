/*
 * Copyright 2015-2021, James Steven Perry. All rights reserved.
 */

package com.jstevenperry.sportsnet.nba.persistence;

import com.jstevenperry.sportsnet.framework.model.ResourceType;
import com.jstevenperry.sportsnet.framework.persistence.AbstractSeasonDataCsvDao;
import com.jstevenperry.sportsnet.framework.persistence.FileProcessor;
import com.jstevenperry.sportsnet.framework.persistence.SeasonDataDao;
import com.jstevenperry.sportsnet.framework.util.AbstractNetworkUtils;
import com.jstevenperry.sportsnet.nba.config.SportsnetProperties;
import com.jstevenperry.sportsnet.nba.model.NbaSeasonData;
import org.apache.commons.lang3.StringUtils;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Qualifier;

import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.stream.Collectors;

public class NbaSeasonDataFlatFileDao extends AbstractSeasonDataCsvDao<NbaSeasonData> implements SeasonDataDao<NbaSeasonData> {

    private static final Logger log = LoggerFactory.getLogger(NbaSeasonDataFlatFileDao.class);
    private final AbstractNetworkUtils networkUtils;
    private final SportsnetProperties sportsnetProperties;

    private static final int TEAM_STATS_INDEX = 1;
    private static final int OPPONENT_STATS_INDEX = 2;
    private static final int ADVANCED_STATS_INDEX = 3;

    public NbaSeasonDataFlatFileDao(@Qualifier("nbaNetworkUtils") final AbstractNetworkUtils networkUtils,
                                    final SportsnetProperties sportsnetProperties) {
        super(networkUtils);
        this.networkUtils = networkUtils;
        this.sportsnetProperties = sportsnetProperties;
    }

    private static NbaSeasonData getSeasonDataComputeIfAbsent(final Map<String, NbaSeasonData> teamSeasonDataMap,
                                                              final String teamName) {
        return teamSeasonDataMap.computeIfAbsent(teamName, k -> {
            // Season data not found for this team, create it and set team name (k, the key to the map)
            NbaSeasonData nbaSeasonData = new NbaSeasonData();
            nbaSeasonData.setTeamName(k);
            return nbaSeasonData;
        });
    }

    @Override
    protected String[][] getDataFileNames() {
        return new String[][]{
                {"2008", "2008-09-Team-Stats.csv", "2008-09-Opponent-Stats.csv", "2008-09-Advanced-Stats.csv"},
                {"2009", "2009-10-Team-Stats.csv", "2009-10-Opponent-Stats.csv", "2009-10-Advanced-Stats.csv"},
                {"2010", "2010-11-Team-Stats.csv", "2010-11-Opponent-Stats.csv", "2010-11-Advanced-Stats.csv"},
                {"2011", "2011-12-Team-Stats.csv", "2011-12-Opponent-Stats.csv", "2011-12-Advanced-Stats.csv"},
                {"2012", "2012-13-Team-Stats.csv", "2012-13-Opponent-Stats.csv", "2012-13-Advanced-Stats.csv"},
                {"2013", "2013-14-Team-Stats.csv", "2013-14-Opponent-Stats.csv", "2013-14-Advanced-Stats.csv"},
                {"2014", "2014-15-Team-Stats.csv", "2014-15-Opponent-Stats.csv", "2014-15-Advanced-Stats.csv"},
                {"2015", "2015-16-Team-Stats.csv", "2015-16-Opponent-Stats.csv", "2015-16-Advanced-Stats.csv"},
                {"2016", "2016-17-Team-Stats.csv", "2016-17-Opponent-Stats.csv", "2016-17-Advanced-Stats.csv"},
                {"2017", "2017-18-Team-Stats.csv", "2017-18-Opponent-Stats.csv", "2017-18-Advanced-Stats.csv"},
                {"2018", "2018-19-Team-Stats.csv", "2018-19-Opponent-Stats.csv", "2018-19-Advanced-Stats.csv"},
                {"2019", "2019-20-Team-Stats.csv", "2019-20-Opponent-Stats.csv", "2019-20-Advanced-Stats.csv"},
                {"2020", "2020-21-Team-Stats.csv", "2020-21-Opponent-Stats.csv", "2020-21-Advanced-Stats.csv"},
                {"2021", "2021-22-Team-Stats.csv", "2021-22-Opponent-Stats.csv", "2021-22-Advanced-Stats.csv"},
                {"2022", "2022-23-Team-Stats.csv", "2022-23-Opponent-Stats.csv", "2022-23-Advanced-Stats.csv"},
                {"2023", "2023-24-Team-Stats.csv", "2023-24-Opponent-Stats.csv", "2023-24-Advanced-Stats.csv"},
        };
    }

    @Override
    protected int getNumberOfFields() {
        throw new UnsupportedOperationException("getNumberOfFields() is not implemented. Reason = not appropriate for this class.");
    }

    @Override
    protected Map<String, NbaSeasonData> loadData(final Map<Integer, Map<String, NbaSeasonData>> database, final Integer year) {
        log.info("loadData({}): Loading season data database...", year);
        Map<String, NbaSeasonData> seasonDataMap = null;
        for (final String[] seasonDataEntry : getDataFileNames()) {
            Integer yearFromFile = Integer.parseInt(seasonDataEntry[0]);
            if (year.equals(yearFromFile)) {
                for (int seasonDataFileIndex = 1; seasonDataFileIndex < seasonDataEntry.length; seasonDataFileIndex++) {
                    String seasonDataFileName = seasonDataEntry[seasonDataFileIndex];
                    log.debug("loadData: Season data file name: {}", seasonDataFileName);
                    final String seasonDataFileUrl = networkUtils.computeDataFileUrl(sportsnetProperties, sportsnetProperties.getSportsnetNbaUri(), year, seasonDataFileName, ResourceType.SEASON_DATA_FILE);
                    seasonDataMap = database.computeIfAbsent(year, k -> new ConcurrentHashMap<>());
                    switch (seasonDataFileIndex) {
                        case TEAM_STATS_INDEX -> processTeamStatsFile(year, seasonDataFileUrl, seasonDataMap);
                        case OPPONENT_STATS_INDEX -> processOpponentStatsFile(year, seasonDataFileUrl, seasonDataMap);
                        case ADVANCED_STATS_INDEX -> processAdvancedStatsFile(year, seasonDataFileUrl, seasonDataMap);
                    }
                }
                break;
            }
        }
        log.error("loadData({}): Season Data Map is null. THIS IS NOT GOOD!", year);
        return seasonDataMap;
    }

    private void processTeamStatsFile(final Integer year,
                                      final String seasonDataFileName,
                                      final Map<String, NbaSeasonData> teamSeasonDataMap) {
        processSeasonDataFile(year, seasonDataFileName, teamSeasonDataMap, new FileProcessor<>() {
            @Override
            public String getRequiredFilenameEnding() {
                return String.format("%s?resourceType=%s&year=%d", "Team-Stats.csv", ResourceType.SEASON_DATA_FILE, year);
            }

            @Override
            public int getNumberOfFields() {
                return 25;
            }

            @Override
            public NbaSeasonData parseAndProcessFileLine(final String[] line, final Map<String, NbaSeasonData> teamSeasonDataMap) {
                return parseAndProcessTeamStatsFileLine(line, teamSeasonDataMap);
            }

            @Override
            public int getNumberOfHeaderLines() {
                return 1;
            }

            private NbaSeasonData parseAndProcessTeamStatsFileLine(final String[] line,
                                                                   final Map<String, NbaSeasonData> teamSeasonDataMap) {
                String teamName = StringUtils.remove(StringUtils.remove(StringUtils.trim(line[1]), '*'), '.');
                NbaSeasonData seasonData = getSeasonDataComputeIfAbsent(teamSeasonDataMap, teamName);
                seasonData.setTeamStatsRank(Integer.parseInt(nice(StringUtils.trim(line[0]))));
                seasonData.setGamesPlayed(Integer.parseInt(nice(StringUtils.trim(line[2]))));
                seasonData.setMinutesPlayed(Integer.parseInt(nice(StringUtils.trim(line[3]))));
                seasonData.setFieldGoals(Integer.parseInt(nice(StringUtils.trim(line[4]))));
                seasonData.setFieldGoalAtt(Integer.parseInt(nice(StringUtils.trim(line[5]))));
                seasonData.setThreePointers(Integer.parseInt(nice(StringUtils.trim(line[7]))));
                seasonData.setThreePointerAtt(Integer.parseInt(nice(StringUtils.trim(line[8]))));
                seasonData.setTwoPointers(Integer.parseInt(nice(StringUtils.trim(line[10]))));
                seasonData.setTwoPointerAtt(Integer.parseInt(nice(StringUtils.trim(line[11]))));
                seasonData.setFreeThrows(Integer.parseInt(nice(StringUtils.trim(line[13]))));
                seasonData.setFreeThrowAtt(Integer.parseInt(nice(StringUtils.trim(line[14]))));
                seasonData.setOffensiveRebounds(Integer.parseInt(nice(StringUtils.trim(line[16]))));
                seasonData.setDefensiveRebounds(Integer.parseInt(nice(StringUtils.trim(line[17]))));
                // ignore total rebounds
                seasonData.setAssists(Integer.parseInt(nice(StringUtils.trim(line[19]))));
                seasonData.setSteals(Integer.parseInt(nice(StringUtils.trim(line[20]))));
                seasonData.setBlocks(Integer.parseInt(nice(StringUtils.trim(line[21]))));
                seasonData.setTurnovers(Integer.parseInt(nice(StringUtils.trim(line[22]))));
                seasonData.setFouls(Integer.parseInt(nice(StringUtils.trim(line[23]))));
                seasonData.setPoints(Integer.parseInt(nice(StringUtils.trim(line[24]))));

                return seasonData;
            }
        });
    }

    private void processOpponentStatsFile(final Integer year,
                                          final String seasonDataFileName,
                                          final Map<String, NbaSeasonData> teamSeasonDataMap) {
        processSeasonDataFile(year, seasonDataFileName, teamSeasonDataMap, new FileProcessor<>() {

            @Override
            public String getRequiredFilenameEnding() {
                return String.format("%s?resourceType=%s&year=%d", "Opponent-Stats.csv", ResourceType.SEASON_DATA_FILE, year);
            }

            @Override
            public int getNumberOfFields() {
                return 25;
            }

            @Override
            public int getNumberOfHeaderLines() {
                return 1;
            }

            @Override
            public NbaSeasonData parseAndProcessFileLine(final String[] line, final Map<String, NbaSeasonData> teamSeasonDataMap) {
                String teamName = StringUtils.remove(StringUtils.remove(StringUtils.trim(line[1]), '*'), '.');
                NbaSeasonData seasonData = getSeasonDataComputeIfAbsent(teamSeasonDataMap, teamName);
                seasonData.setOppStatsRank(Integer.parseInt(nice(StringUtils.trim(line[0]))));
                seasonData.setOppGamesPlayed(Integer.parseInt(nice(StringUtils.trim(line[2]))));
                seasonData.setOppMinutesPlayed(Integer.parseInt(nice(StringUtils.trim(line[3]))));
                seasonData.setOppFieldGoals(Integer.parseInt(nice(StringUtils.trim(line[4]))));
                seasonData.setOppFieldGoalAtt(Integer.parseInt(nice(StringUtils.trim(line[5]))));
                seasonData.setOppThreePointers(Integer.parseInt(nice(StringUtils.trim(line[7]))));
                seasonData.setOppThreePointerAtt(Integer.parseInt(nice(StringUtils.trim(line[8]))));
                seasonData.setOppTwoPointers(Integer.parseInt(nice(StringUtils.trim(line[10]))));
                seasonData.setOppTwoPointerAtt(Integer.parseInt(nice(StringUtils.trim(line[11]))));
                seasonData.setOppFreeThrows(Integer.parseInt(nice(StringUtils.trim(line[13]))));
                seasonData.setOppFreeThrowAtt(Integer.parseInt(nice(StringUtils.trim(line[14]))));
                seasonData.setOppOffensiveRebounds(Integer.parseInt(nice(StringUtils.trim(line[16]))));
                seasonData.setOppDefensiveRebounds(Integer.parseInt(nice(StringUtils.trim(line[17]))));
                // ignore total rebounds
                seasonData.setOppAssists(Integer.parseInt(nice(StringUtils.trim(line[19]))));
                seasonData.setOppSteals(Integer.parseInt(nice(StringUtils.trim(line[20]))));
                seasonData.setOppBlocks(Integer.parseInt(nice(StringUtils.trim(line[21]))));
                seasonData.setOppTurnovers(Integer.parseInt(nice(StringUtils.trim(line[22]))));
                seasonData.setOppFouls(Integer.parseInt(nice(StringUtils.trim(line[23]))));
                seasonData.setOppPoints(Integer.parseInt(nice(StringUtils.trim(line[24]))));

                return seasonData;
            }
        });
    }

    private void processAdvancedStatsFile(final Integer year,
                                          final String seasonDataFileName,
                                          final Map<String, NbaSeasonData> teamSeasonDataMap) {
        processSeasonDataFile(year, seasonDataFileName, teamSeasonDataMap, new FileProcessor<>() {
            @Override
            public String getRequiredFilenameEnding() {
                return String.format("%s?resourceType=%s&year=%d", "Advanced-Stats.csv", ResourceType.SEASON_DATA_FILE, year);
            }

            @Override
            public int getNumberOfFields() {
                return 31;
            }

            @Override
            public NbaSeasonData parseAndProcessFileLine(final String[] line, final Map<String, NbaSeasonData> map) {
                String teamName = StringUtils.remove(StringUtils.remove(StringUtils.trim(line[1]), '*'), '.');
                NbaSeasonData seasonData = getSeasonDataComputeIfAbsent(teamSeasonDataMap, teamName);
                seasonData.setAge(Double.parseDouble(nice(StringUtils.trim(StringUtils.remove(line[2], '%')))));
                seasonData.setWins(Integer.parseInt(nice(StringUtils.trim(line[3]))));
                seasonData.setLosses(Integer.parseInt(nice(StringUtils.trim(line[4]))));
                seasonData.setPythagoreanWins(Integer.parseInt(nice(StringUtils.trim(line[5]))));
                seasonData.setPythagoreanLosses(Integer.parseInt(nice(StringUtils.trim(line[6]))));
                seasonData.setMarginOfVictory(Double.parseDouble(nice(StringUtils.trim(StringUtils.remove(line[7], '%')))));
                seasonData.setStrengthOfSchedule(Double.parseDouble(nice(StringUtils.trim(StringUtils.remove(line[8], '%')))));
                seasonData.setSimpleRatingSystem(Double.parseDouble(nice(StringUtils.trim(line[9]))));

                return seasonData;
            }

            @Override
            public int getNumberOfHeaderLines() {
                return 2;
            }
        });
    }

    @Override
    public List<NbaSeasonData> fetchAllByYear(final Integer year) {
        Map<String, NbaSeasonData> teamSeasonDataMap = getSeasonDataMap(year);
        List<NbaSeasonData> ret = teamSeasonDataMap.keySet()
                .stream()
                .map(teamSeasonDataMap::get)
                .collect(Collectors.toList());
        log.debug(String.format("fetchAllByYear(%d): Returning %d records.", year, ret.size()));
        return ret;
    }

    @Override
    public NbaSeasonData fetchByYearAndTeamName(final Integer year, final String teamName) {
        NbaSeasonData ret;
        Map<String, NbaSeasonData> teamSeasonDataMap = getSeasonDataMap(year);
        ret = teamSeasonDataMap.get(teamName);

        log.trace("fetchByYearAndTeamName({}, {}): Returning NbaSeasonData: {}", year, teamName, ret);
        return ret;
    }

    @Override
    public Integer getNumberOfInputs() {
        return new NbaSeasonData().getNumberOfFields();
    }

}
